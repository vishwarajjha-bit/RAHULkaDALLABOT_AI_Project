"""Fast stdlib unittest suite verifying pure logic across config, core, services, and engine."""

from __future__ import annotations

import os
import random
import tempfile
import unittest
from types import SimpleNamespace

from config.settings import Settings, load_settings
from core.context_buffer import ContextBuffer, ContextMessage, CooldownTracker, LoopGuard
from core.security import SessionCipher, has_permission, mask_phone, redact_secret
from engine.account_manager import calculate_typing_delay
from engine.tagger import (
    chunk_members,
    extract_reply_message_id,
    format_batch_mentions,
    format_progress_bar,
    should_skip_participant,
)
from services.backup_service import format_readable_report
from services.bot_api import (
    BotAPI,
    auto_button_style,
    blocks_to_html,
    blocks_to_rich_html,
    build_inline_button,
    build_rich_dashboard,
    build_rich_panel,
    build_welcome_animation_frames,
    chunk_reveal_frames,
    extract_rich_media,
    rich_table,
    to_sans_bold,
    to_small_caps,
)
from services.prompts import (
    build_chat_messages,
    build_tag_gen_messages,
    clean_short_reply,
    parse_generated_lines,
)


class TestConfigAndSecurity(unittest.TestCase):
    def test_settings_validation_catches_placeholders(self) -> None:
        s = Settings(bot_token="YOUR_TELEGRAM_BOT_TOKEN_HERE", api_id=0, api_hash="", admin_ids=[])
        errs = s.validate_for_runtime()
        self.assertGreaterEqual(len(errs), 4)

    def test_settings_load_env(self) -> None:
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".env") as tmp:
            tmp.write(
                "BOT_TOKEN=123:abc\n"
                "API_ID=4242\n"
                "API_HASH=hashvalue\n"
                "ADMIN_IDS=111, 222\n"
                "APINEX_BASE_URL=https://api.apinex.bond/v1/\n"
                "APINEX_MODEL=free/deepseek-v4.1-flash\n"
            )
            env_path = tmp.name
        try:
            s = load_settings(env_path)
            self.assertEqual(s.super_owner_id, 111)
            self.assertEqual(s.admin_ids, [111, 222])
            self.assertEqual(s.normalized_base_url, "https://api.apinex.bond/v1")
            self.assertEqual(s.effective_tag_model, "free/deepseek-v4.1-flash")
            self.assertEqual(s.validate_for_runtime(), [])
        finally:
            os.unlink(env_path)

    def test_masking_and_redaction(self) -> None:
        self.assertTrue(mask_phone("+919876543210").startswith("+91"))
        self.assertTrue(mask_phone("+919876543210").endswith("3210"))
        self.assertNotIn("87654", mask_phone("+919876543210"))
        self.assertEqual(redact_secret("sk-apx-1234567890"), "sk-a...7890")
        self.assertEqual(redact_secret(""), "not-set")

    def test_session_cipher_plain_mode_roundtrip(self) -> None:
        cipher = SessionCipher("")
        enc = cipher.encrypt("sample_session_string")
        self.assertTrue(enc.startswith("plain:"))
        self.assertEqual(cipher.decrypt(enc), "sample_session_string")

    def test_acl_permissions(self) -> None:
        self.assertTrue(has_permission(10, 10, [10], None, "admins"))
        self.assertTrue(has_permission(20, 10, [10], ["tagger"], "tagger"))
        self.assertFalse(has_permission(20, 10, [10], ["tagger"], "admins"))
        self.assertFalse(has_permission(30, 10, [10], None, "any"))


class TestContextAndLoopGuard(unittest.TestCase):
    def test_context_buffer_isolates_groups_and_builds_thread(self) -> None:
        buf = ContextBuffer(max_messages=10)
        buf.add(1, -100, ContextMessage(1, 10, "Asha", "chai pe chale?"))
        buf.add(1, -100, ContextMessage(2, 20, "Me", "haan mast idea", reply_to_msg_id=1, is_managed_account=True))
        buf.add(1, -100, ContextMessage(3, 30, "Ravi", "mujhe bhi bulao", reply_to_msg_id=2))
        buf.add(1, -200, ContextMessage(10, 40, "Other", "different group"))

        self.assertEqual(len(buf.get(1, -200)), 1)
        thread = buf.get_thread(1, -100, 3)
        self.assertEqual([m.msg_id for m in thread], [1, 2, 3])

    def test_loop_guard_stops_infinite_bot_chains(self) -> None:
        guard = LoopGuard(max_consecutive_bot_replies=2, reset_seconds=60.0)
        self.assertTrue(guard.can_managed_account_reply(-100, True, now=10.0))
        guard.record_managed_reply(-100, now=10.0)
        guard.record_managed_reply(-100, now=12.0)
        self.assertFalse(guard.can_managed_account_reply(-100, True, now=15.0))
        guard.record_human_message(-100)
        self.assertTrue(guard.can_managed_account_reply(-100, True, now=16.0))

    def test_cooldown_tracker(self) -> None:
        cd = CooldownTracker()
        self.assertTrue(cd.is_ready(("dm", 1, 99), 3600, now=100.0))
        cd.mark(("dm", 1, 99), now=100.0)
        cd.mark(("dm", 2, 99), now=100.0)
        self.assertFalse(cd.is_ready(("dm", 1, 99), 3600, now=1000.0))
        self.assertGreater(cd.remaining_seconds(("dm", 1, 99), 3600, now=1000.0), 2000.0)
        self.assertEqual(cd.clear_dm(1), 1)
        self.assertTrue(cd.is_ready(("dm", 1, 99), 3600, now=1000.0))
        self.assertFalse(cd.is_ready(("dm", 2, 99), 3600, now=1000.0))
        self.assertTrue(cd.is_ready(("dm", 2, 99), 3600, now=3701.0))


class TestPromptsAndBotAPI(unittest.TestCase):
    def test_prompt_builder_stays_honest_and_hinglish(self) -> None:
        from services.prompts import contains_ai_self_reference, user_asked_about_ai

        hist = [
            ContextMessage(1, 10, "Asha", "hello"),
            ContextMessage(2, 99, "Bunty", "hey kya scene hai", is_managed_account=True),
            ContextMessage(3, 10, "Asha", "tum AI ho kya?"),
        ]
        msgs = build_chat_messages(
            "Bunty", "witty chai lover", hist, group_title="Masti GC", my_tg_id=99
        )
        sys_prompt = msgs[0]["content"].lower()
        self.assertIn("hinglish", sys_prompt)
        self.assertIn("never lie", sys_prompt)
        self.assertNotIn("deny being ai", sys_prompt)
        # Verify native multi-turn role mapping distinguishes self (assistant) vs user
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant", "user"])
        self.assertEqual(msgs[2]["content"], "hey kya scene hai")

        # Casual banter does NOT prime 'AI' into the system prompt and respects custom DO/DON'T rules
        custom_rules = "Never call anyone bhai. Always reply in 2-5 words. No emojis."
        casual = build_chat_messages(
            "Bunty", custom_rules, [ContextMessage(1, 10, "Asha", "shitt")], my_tg_id=99
        )
        casual_sys = casual[0]["content"]
        self.assertNotIn("ai-controlled", casual_sys.lower())
        self.assertIn("HIGHEST-PRIORITY CHARACTER INSTRUCTIONS", casual_sys)
        self.assertIn(custom_rules, casual_sys)
        self.assertNotIn("hey, kya scene hai", casual_sys)
        self.assertFalse(user_asked_about_ai("bhai kya haal hai"))
        self.assertTrue(user_asked_about_ai("tum AI ho kya?"))
        self.assertTrue(contains_ai_self_reference("chill na, main toh sirf AI hoon 😉"))
        self.assertFalse(contains_ai_self_reference("arre kya scene hai bhai"))

    def test_name_detection_and_identity_context(self) -> None:
        from services.prompts import clean_display_name, name_called_in_text

        self.assertEqual(clean_display_name("𝐽 𝐴 𝑆 𝑀 𝐼 𝑁 𝐸 💕"), "Jasmine")
        self.assertEqual(clean_display_name("𝐑𝐚𝐡𝐮𝐥 𝐒𝐡𝐚𝐫𝐦𝐚"), "Rahul Sharma")
        self.assertEqual(clean_display_name("💕✨", username="@priya_x"), "priya_x")
        self.assertTrue(name_called_in_text("hey jasmine kya scene", "Jasmine"))
        self.assertTrue(name_called_in_text("cc @jasmine_bot", "JS", "@jasmine_bot"))
        self.assertFalse(name_called_in_text("hello everyone", "Jasmine"))
        self.assertFalse(name_called_in_text("ajay bhai", "Aj"))

        msgs = build_chat_messages(
            "𝐽 𝐴 𝑆 𝑀 𝐼 𝑁 𝐸 💕",
            "Be witty.",
            [ContextMessage(1, 10, "𝐑𝐚𝐡𝐮𝐥", "hello")],
            my_tg_id=99,
            account_username="@jasmine_id",
        )
        sys_txt = msgs[0]["content"]
        self.assertIn("Jasmine (@jasmine_id)", sys_txt)
        self.assertIn("Person you are replying to right now: Rahul", sys_txt)
        self.assertEqual(msgs[1]["content"], "Rahul: hello")

        # Verify replied-to message author/text is passed inline so same-name users aren't confused
        reply_msgs = build_chat_messages(
            "𝐽 𝐴 𝑆 𝑀 𝐼 𝑁 𝐸 💕",
            "Be witty.",
            [
                ContextMessage(
                    5,
                    22,
                    "Lakshman",
                    "@unfunny_ladki iss ladki ka naam batao",
                    reply_to_msg_id=2,
                    reply_to_sender="Jasmine (another user, NOT you)",
                    reply_to_text="Chiiii rahul mera hai tum nhi ho",
                )
            ],
            my_tg_id=99,
            account_username="@unfunny_ladki",
        )
        self.assertIn(
            'Lakshman (replying to Jasmine (another user, NOT you)\'s message: "Chiiii rahul mera hai tum nhi ho")',
            reply_msgs[1]["content"],
        )

        # Verify negation-safe self-introduction name extraction
        from services.prompts import extract_self_introduced_name

        self.assertEqual(extract_self_introduced_name("mera naam Aman hai"), "Aman")
        self.assertEqual(extract_self_introduced_name("my name is Priya Sharma"), "Priya Sharma")
        self.assertEqual(extract_self_introduced_name("mujhe Bunny bulao"), "Bunny")
        self.assertEqual(extract_self_introduced_name("main Rohan hoon"), "Rohan")
        self.assertIsNone(extract_self_introduced_name("aaabe mein rahul nahi hu"))
        self.assertIsNone(extract_self_introduced_name("my name is not Rahul"))
        self.assertIsNone(extract_self_introduced_name("main busy hoon"))

    def test_trigger_words_matching_and_prompt(self) -> None:
        from services.prompts import find_matching_trigger_word, normalize_trigger_word

        self.assertEqual(normalize_trigger_word("  Good   Morning  "), "good morning")
        triggers = ["hi", "hello", "Good Morning", "👋"]
        self.assertEqual(find_matching_trigger_word("hi", triggers), "hi")
        self.assertEqual(find_matching_trigger_word("HI", triggers), "hi")
        self.assertEqual(find_matching_trigger_word("Hi bhai!", triggers), "hi")
        self.assertEqual(find_matching_trigger_word("oyee GOOD morning sabko", triggers), "good morning")
        self.assertEqual(find_matching_trigger_word("👋", triggers), "👋")
        # Must NOT false-match substrings inside other words
        self.assertIsNone(find_matching_trigger_word("this is high quality", triggers))
        self.assertIsNone(find_matching_trigger_word("chai chahiye", triggers))
        self.assertIsNone(find_matching_trigger_word("", triggers))
        self.assertIsNone(find_matching_trigger_word("hi", []))

        msgs = build_chat_messages(
            "Jasmine",
            "Friendly.",
            [ContextMessage(1, 10, "Aman", "HI")],
            mode="reply_only",
            my_tg_id=99,
            trigger_word="hi",
        )
        self.assertIn("trigger word 'hi'", msgs[0]["content"])
        self.assertIn("Never output [SKIP]", msgs[0]["content"])

    def test_clean_short_reply_and_parse_lines(self) -> None:
        self.assertEqual(clean_short_reply('"Rahul: Arre mast idea hai yaar!"'), "Arre mast idea hai yaar!")
        self.assertEqual(clean_short_reply("[SKIP]"), "[SKIP]")
        lines = parse_generated_lines("1. Chai pi li kya?\n- Aaj sab gayab kyu ho?\n* Weekend plan batao!")
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("Chai"))

    def test_tag_gen_messages_clamp_count(self) -> None:
        msgs = build_tag_gen_messages("Bunty", "playful", "GC", count=50, topic_hint="chai")
        self.assertIn("20 unique lines", msgs[0]["content"])

    def test_bot_api_rich_blocks_and_reveal(self) -> None:
        from handlers.keyboards import dashboard_button_groups

        action_rows, control_rows = dashboard_button_groups(global_paused=False, anim_on=True)
        all_cbs = [b.get("callback_data") for row in (action_rows + control_rows) for b in row]
        self.assertIn("trg:menu", all_cbs)
        blocks = build_rich_dashboard(
            "AI Controller",
            "Hello world",
            [("Accounts", "2/2")],
            note="Bio set",
            action_rows=action_rows,
            control_rows=control_rows,
        )
        # Verify official 1D InputRichBlockButtons schema: ONE flat block per row
        btn_blocks = [b for b in blocks if b.get("type") == "buttons"]
        expected_rows = len(action_rows) + len(control_rows)
        self.assertEqual(len(btn_blocks), expected_rows)
        for bb in btn_blocks:
            self.assertEqual(bb.get("align"), "center")
            self.assertTrue(all(isinstance(item, dict) for item in bb["buttons"]))

        cleaned = BotAPI._clean_rich_blocks(blocks)
        for blk in cleaned:
            self.assertNotIn("html_text", blk)
            if blk.get("type") == "buttons":
                for b in blk["buttons"]:
                    self.assertNotIn("icon_custom_emoji_id", b)

        rich_html = blocks_to_rich_html(blocks)
        self.assertIn("<table bordered striped>", rich_html)
        self.assertIn('<tg-button-row align="center">', rich_html)
        self.assertIn('<tg-button type="callback_data" style="success" data="acc:add">', rich_html)

        plain_blocks, extracted = BotAPI._strip_embedded_buttons(blocks)
        self.assertFalse(any(b.get("type") == "buttons" for b in plain_blocks))
        self.assertEqual(len(extracted), expected_rows)

        # Verify premium fonts applied cleanly and button text uses small caps
        self.assertIn(to_sans_bold("AI Controller"), blocks[0]["text"])
        self.assertIn(to_small_caps("Add Account"), action_rows[0][0]["text"])

        rendered = blocks_to_html(blocks)
        self.assertIn(to_sans_bold("AI Controller"), rendered)
        self.assertIn(f"{to_small_caps('Accounts')} │ 2/2", rendered)
        # Embedded buttons must NOT duplicate as text in HTML fallback
        self.assertNotIn(to_small_caps("Add Account"), rendered)

        frames = chunk_reveal_frames("Hello there friend\nWelcome back home", words_per_step=2)
        self.assertGreaterEqual(len(frames), 3)
        self.assertEqual(frames[-1], "Hello there friend\nWelcome back home")

    def test_button_styles_and_safe_backup_report(self) -> None:
        self.assertEqual(auto_button_style("STOP TAGGING"), "danger")
        self.assertEqual(auto_button_style("Start Now"), "success")
        btn = build_inline_button("Accounts", "acc:list")
        self.assertEqual(btn["style"], "primary")
        report = format_readable_report({
            "accounts": [{"id": 1, "display_name": "A", "phone_masked": "+91***1234", "status": "online", "is_active": 1, "dm_enabled": 1}],
            "group_configs": [],
            "sub_admins": [],
        })
        self.assertIn("omitted", report.lower())
        self.assertNotIn("2FA Password", report)

    def test_rich_table_custom_emojis_and_panel_builder(self) -> None:
        from handlers.keyboards import icon_btn
        from services.emoji_pack import EmojiRegistry

        reg = EmojiRegistry(use_preloaded=True)
        tbl = rich_table(
            headers=[("Metric", f"{reg.render_html('stats')} Metric"), "Status"],
            rows=[
                (
                    ("Accounts", f"{reg.render_html('accounts')} Accounts"),
                    ("Active", f"{reg.render_html('online')} Active"),
                ),
            ],
        )
        rows = [[icon_btn("Revive GC", "tag:start", "rocket", reg, style="success")]]
        panel = build_rich_panel(
            title="Panel Title",
            table=tbl,
            rows=rows,
        )
        rich_html = blocks_to_rich_html(panel)
        # Custom emoji MUST render unescaped inside both <th> and <td>
        self.assertIn(f'<th><tg-emoji emoji-id="{reg.get_id("stats")}">', rich_html)
        self.assertIn(f'<td><tg-emoji emoji-id="{reg.get_id("accounts")}">', rich_html)
        self.assertIn(f'<td><tg-emoji emoji-id="{reg.get_id("online")}">', rich_html)
        # <tg-button> must carry the exact matching Unicode fallback emoji (not generic ✨)
        self.assertIn(f'<tg-emoji emoji-id="{reg.get_id("rocket")}">🚀</tg-emoji>', rich_html)

        # JSON blocks mode MUST strip html_text from cells and internal keys from buttons
        cleaned = BotAPI._clean_rich_blocks(panel)
        for blk in cleaned:
            self.assertNotIn("html_text", blk)
            if blk.get("type") == "table":
                for row in blk["rows"]:
                    for cell in row:
                        self.assertNotIn("html_text", cell)
            if blk.get("type") == "buttons":
                for b in blk["buttons"]:
                    self.assertNotIn("icon_custom_emoji_id", b)
                    self.assertNotIn("_fallback_emoji", b)

        # reply_markup sanitizer must strip _fallback_emoji while keeping style/icon_custom_emoji_id
        sanitized = BotAPI._strip_internal_button_fields({"inline_keyboard": rows})
        self.assertNotIn("_fallback_emoji", sanitized["inline_keyboard"][0][0])
        self.assertEqual(sanitized["inline_keyboard"][0][0]["icon_custom_emoji_id"], reg.get_id("rocket"))

        # HTML fallback table stays clean escaped text (no raw <tg-emoji> inside <pre>)
        plain_html = blocks_to_html(panel)
        self.assertIn("<pre>", plain_html)
        self.assertNotIn("&lt;tg-emoji", plain_html)

    def test_welcome_animation_reveal_and_erase(self) -> None:
        banner = to_sans_bold("WELCOME BACK!")
        reveal, erase = build_welcome_animation_frames(banner, chars_per_step=1)
        # 12 non-space characters -> 12 distinct typing frames, starting at first letter
        self.assertEqual(reveal[0], banner[0])
        self.assertEqual(reveal[-1], banner)
        self.assertEqual(len(reveal), len(banner.replace(" ", "")))
        for a, b in zip(reveal, reveal[1:]):
            self.assertLess(len(a), len(b))
        self.assertEqual(len(erase), len(reveal) - 1)
        self.assertEqual(erase[-1], reveal[0])

    def test_dashboard_hero_video_below_headline(self) -> None:
        blocks = build_rich_dashboard(
            title="AI Group Controller",
            subtitle="Sub line",
            metrics=[("Status", "Active")],
            hero_video_file_id="BAACAgUAAxkBAAtestvid",
            hero_video_kind="video",
        )
        # Video block MUST be placed directly after main H1 headline
        self.assertEqual(blocks[0]["type"], "section_heading")
        self.assertEqual(blocks[1]["type"], "video")
        self.assertEqual(blocks[2]["type"], "paragraph")

        rich_html = blocks_to_rich_html(blocks)
        h1_pos = rich_html.find("<h1>")
        vid_pos = rich_html.find('<video src="tg://video?id=dash_hero_video"></video>')
        tbl_pos = rich_html.find("<table")
        self.assertGreaterEqual(h1_pos, 0)
        self.assertGreater(vid_pos, h1_pos)
        self.assertGreater(tbl_pos, vid_pos)

        media = extract_rich_media(blocks)
        self.assertEqual(len(media), 1)
        self.assertEqual(media[0]["id"], "dash_hero_video")
        self.assertEqual(media[0]["media"]["type"], "video")
        self.assertEqual(media[0]["media"]["media"], "BAACAgUAAxkBAAtestvid")
        self.assertTrue(media[0]["media"]["supports_streaming"])

        cleaned = BotAPI._clean_rich_blocks(blocks)
        self.assertEqual(cleaned[1]["type"], "video")
        self.assertEqual(cleaned[1]["video"], "BAACAgUAAxkBAAtestvid")
        self.assertNotIn("file_id", cleaned[1])


class TestTaggerHelpers(unittest.TestCase):
    def test_progress_chunk_and_mentions(self) -> None:
        self.assertEqual(format_progress_bar(5, 10, length=10), "[█████░░░░░] 50%")
        chunks = chunk_members([1, 2, 3, 4, 5], 2)
        self.assertEqual(chunks, [[1, 2], [3, 4], [5]])
        normal = format_batch_mentions([(101, "Asha"), (102, "Ravi")], emoji_mode=False)
        self.assertIn("[Asha](tg://user?id=101)", normal)
        ghost = format_batch_mentions([(101, "Asha")], emoji_mode=True, rng=random.Random(7))
        self.assertIn("tg://user?id=101", ghost)
        self.assertNotIn("Asha", ghost)

    def test_extract_reply_id_and_filter(self) -> None:
        self.assertEqual(extract_reply_message_id("https://t.me/c/1234567/890?single"), 890)
        self.assertEqual(extract_reply_message_id("421"), 421)
        self.assertIsNone(extract_reply_message_id("invalid"))
        self.assertTrue(should_skip_participant(SimpleNamespace(id=777000, bot=False, deleted=False)))
        self.assertTrue(should_skip_participant(SimpleNamespace(id=123, bot=True, deleted=False)))
        self.assertTrue(should_skip_participant(SimpleNamespace(id=123, bot=False, deleted=False, participant=SimpleNamespace(anonymous=True))))
        self.assertFalse(should_skip_participant(SimpleNamespace(id=12345, bot=False, deleted=False)))

    def test_typing_delay_bounds(self) -> None:
        short_d = calculate_typing_delay("hi")
        long_d = calculate_typing_delay("x" * 100)
        self.assertGreaterEqual(short_d, 2.2)
        self.assertLess(short_d, long_d)
        self.assertLessEqual(calculate_typing_delay("x" * 500), 16.0)


class TestEmojiRegistry(unittest.TestCase):
    def test_pack_slug_and_entity_extraction(self) -> None:
        from services.emoji_pack import (
            EmojiRegistry,
            extract_custom_emojis_from_message,
            extract_pack_short_name,
        )
        from handlers.keyboards import icon_btn

        self.assertEqual(extract_pack_short_name("https://t.me/addemoji/MyCoolPack"), "MyCoolPack")
        self.assertEqual(extract_pack_short_name("https://t.me/addstickers/FunStickers"), "FunStickers")
        self.assertIsNone(extract_pack_short_name("bad link!!"))

        msg = {
            "text": "🔥✨ hi",
            "entities": [
                {"type": "custom_emoji", "offset": 0, "length": 2, "custom_emoji_id": "5368324170671202286"},
            ],
        }
        pairs = extract_custom_emojis_from_message(msg)
        self.assertEqual(pairs, [("🔥", "5368324170671202286")])

        reg = EmojiRegistry(use_preloaded=False)
        stats = reg.add_pairs(pairs)
        self.assertEqual(stats["added"], 1)
        self.assertEqual(reg.get_id("fire"), "5368324170671202286")
        # Crucial: unrelated slots MUST stay None instead of getting a random fire emoji!
        self.assertIsNone(reg.get_id("add"))
        self.assertIsNone(reg.get_id("backup"))
        self.assertIn('<tg-emoji emoji-id="5368324170671202286">', reg.render_html("fire"))

        # Synonym matching works semantically (📦 -> backup)
        syn_stats = reg.add_pairs([("📦", "5999999999999999999")])
        self.assertEqual(reg.get_id("backup"), "5999999999999999999")
        self.assertGreaterEqual(syn_stats["matched_slots"], 1)

        # Manual exact slot bind works for any chosen button
        self.assertTrue(reg.set_slot("add", "5111111111111111111", base_emoji="➕"))
        btn_obj = icon_btn("Add Account", "acc:add", "add", reg, style="success")
        self.assertEqual(btn_obj["icon_custom_emoji_id"], "5111111111111111111")

        # Unbound slot keeps its clean default Unicode prefix and no random icon id
        pause_btn = icon_btn("Pause", "dash:pause_all", "pause", reg, style="danger")
        self.assertNotIn("icon_custom_emoji_id", pause_btn)
        self.assertTrue(pause_btn["text"].startswith("⏸"))

    def test_preloaded_registry_and_overrides(self) -> None:
        from services.emoji_pack import (
            BROKEN_SLOT_IDS,
            PRELOADED_CUSTOM_EMOJIS,
            EmojiRegistry,
            extract_custom_emojis_from_message,
        )

        reg = EmojiRegistry(use_preloaded=True)
        self.assertEqual(len(reg.slot_ids), len(PRELOADED_CUSTOM_EMOJIS))
        self.assertGreaterEqual(len(reg.slot_ids), 25)
        self.assertEqual(reg.get_id("crown"), "5357315181649076022")
        self.assertEqual(reg.get_id("rocket"), "5445284980978621387")
        # Known broken BOLT ID must never be bound to bolt
        self.assertIsNone(reg.get_id("bolt"))
        self.assertFalse(reg.set_slot("bolt", BROKEN_SLOT_IDS["bolt"], base_emoji="⚡"))

        # Custom-emoji sticker extraction works directly
        stk_msg = {"sticker": {"custom_emoji_id": "5424972470023104089", "emoji": "🔥"}}
        self.assertEqual(extract_custom_emojis_from_message(stk_msg), [("🔥", "5424972470023104089")])

        # Plain Unicode override clears custom ID for that exact slot
        self.assertTrue(reg.set_slot_unicode("crown", "🎯"))
        self.assertIsNone(reg.get_id("crown"))
        self.assertEqual(reg.render_html("crown"), "🎯")

        # Intro emoji defaults OFF out of the box (user can enable + set timing) & all 17 unique vcBot IDs are in the pool
        self.assertFalse(reg.intro_enabled)
        self.assertAlmostEqual(reg.intro_duration, 1.8)
        self.assertIn("5445284980978621387", reg.intro_emoji_html)
        pool_ids = {eid for _fb, eid in reg.pool}
        self.assertIn("5397916757333648639", pool_ids)
        self.assertEqual(len(pool_ids), 17)


if __name__ == "__main__":
    unittest.main()
