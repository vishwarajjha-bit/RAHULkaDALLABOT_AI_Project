"""Hinglish persona prompt builder for natural, playful group chat and AI auto-gen tagging."""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Optional

from config.constants import DEFAULT_PERSONA_DESCRIPTION
from core.context_buffer import ContextMessage

_USER_ASKED_AI_RE = re.compile(
    r"\b(?:ai|a\.i\.?|bot|robot|chatgpt|gpt|gemini|claude|deepseek|llm|"
    r"auto\s*reply|automated|fake\s*(?:id|account)?|asli|real\s*(?:person|human|ladki|ladka)?|"
    r"human|insaan|insan|machine)\b",
    re.IGNORECASE,
)

_SELF_AI_MENTION_RE = re.compile(
    r"(?:\b(?:i'?m|i am|main|mai|mein|me)\b.{0,22}\b(?:ai|bot|robot|language model|assistant|automated)\b"
    r"|\bas an ai\b"
    r"|\bai[- ]controlled\b)",
    re.IGNORECASE,
)


def user_asked_about_ai(text: str) -> bool:
    """Return True when the incoming message asks or hints about AI/bot identity."""
    return bool(_USER_ASKED_AI_RE.search(text or ""))


def contains_ai_self_reference(reply: str) -> bool:
    """Return True when a generated reply explicitly calls itself an AI/bot."""
    return bool(_SELF_AI_MENTION_RE.search(reply or ""))


def clean_display_name(raw: str, username: str = "", fallback: str = "Member") -> str:
    """Normalize stylized Unicode Telegram names into clean, LLM-readable text."""
    text = unicodedata.normalize("NFKD", raw or "")
    # Drop combining marks (accents/decorations) and keep readable letters, digits, basic separators
    kept_chars: List[str] = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith(("L", "N")) or ch in {" ", "-", "'", "_"}:
            kept_chars.append(ch)
        elif cat.startswith("Z"):
            kept_chars.append(" ")
    cleaned = re.sub(r"\s+", " ", "".join(kept_chars)).strip(" -_'")

    # Collapse aesthetic single-letter spacing like "J A S M I N E" -> "JASMINE"
    tokens = cleaned.split()
    if len(tokens) >= 3 and sum(1 for t in tokens if len(t) == 1 and t.isalpha()) >= len(tokens) - 1:
        merged: List[str] = []
        buf = ""
        for t in tokens:
            if len(t) == 1 and t.isalpha():
                buf += t
            else:
                if buf:
                    merged.append(buf)
                    buf = ""
                merged.append(t)
        if buf:
            merged.append(buf)
        cleaned = " ".join(merged)

    # Convert noisy ALL-CAPS single/short words like "JASMINE" -> "Jasmine"
    if cleaned and cleaned.isupper() and len(cleaned) >= 3:
        cleaned = cleaned.title()

    cleaned = cleaned[:32].strip()
    if cleaned:
        return cleaned
    clean_user = (username or "").strip().lstrip("@")
    if clean_user:
        return clean_user[:32]
    return fallback


def name_called_in_text(text: str, self_name: str, self_username: str = "") -> bool:
    """Return True when someone calls this account by its clean first name or @username."""
    msg = (text or "").strip()
    if not msg:
        return False
    low = msg.lower()
    uname = (self_username or "").strip().lstrip("@").lower()
    if uname and f"@{uname}" in low:
        return True
    first = (self_name or "").strip().split()[0].lower() if (self_name or "").strip() else ""
    if len(first) >= 3 and first.isalpha():
        return bool(re.search(rf"\b{re.escape(first)}\b", low))
    return False


def normalize_trigger_word(raw: str) -> str:
    """Collapse internal whitespace and lowercase a trigger word/phrase."""
    return " ".join((raw or "").split()).strip().lower()


def _trigger_matches_text(text: str, normalized_trigger: str) -> bool:
    if not text or not normalized_trigger:
        return False
    parts = [re.escape(tok) for tok in normalized_trigger.split()]
    body = r"\s+".join(parts)
    # Apply Unicode-safe word boundaries only on sides that start/end with word chars
    left = r"(?<!\w)" if normalized_trigger[0].isalnum() or normalized_trigger[0] == "_" else ""
    right = r"(?!\w)" if normalized_trigger[-1].isalnum() or normalized_trigger[-1] == "_" else ""
    pattern = f"{left}{body}{right}"
    return bool(re.search(pattern, text, flags=re.IGNORECASE | re.UNICODE))


def find_matching_trigger_word(text: str, trigger_words: List[str]) -> Optional[str]:
    """Return the matched trigger word/phrase (case-insensitive whole-word/phrase match), preferring longer phrases."""
    msg = (text or "").strip()
    if not msg or not trigger_words:
        return None
    normalized_list = sorted(
        {norm for w in trigger_words if (norm := normalize_trigger_word(w))},
        key=len,
        reverse=True,
    )
    for trig in normalized_list:
        if _trigger_matches_text(msg, trig):
            return trig
    return None


_INTRO_NAME_PATTERNS = (
    re.compile(r"\b(?:mera\s+(?:naam|name)|my\s+name\s+is|name\s+is)\s+([A-Za-z][A-Za-z ]{1,24})", re.IGNORECASE),
    re.compile(r"\b(?:call\s+me|mujhe\s+|log\s+mujhe\s+)([A-Za-z][A-Za-z]{1,18})\s+(?:bulao|bulana|bula|kehna|kaho|bolna)\b", re.IGNORECASE),
    re.compile(r"\bcall\s+me\s+([A-Za-z][A-Za-z]{1,18})\b", re.IGNORECASE),
    re.compile(r"\b(?:i\s*'?m|i\s+am|main|mai|mein)\s+([A-Za-z][A-Za-z]{2,18})\s+(?:hu|hoon|hun|here)\b", re.IGNORECASE),
)

_NON_NAME_WORDS = frozenset({
    "ai", "bot", "robot", "human", "insaan", "insan", "busy", "free", "fine", "good", "bad",
    "happy", "sad", "bored", "tired", "angry", "single", "taken", "online", "offline",
    "sleeping", "here", "there", "nahi", "nhi", "not", "no", "yes", "haan", "han", "kuch",
    "koi", "bas", "thik", "theek", "mast", "pagal", "girl", "boy", "ladka", "ladki", "bhai",
    "bro", "sis", "yaar", "dost", "friend", "ghar", "bahar", "bimar", "hungry", "ready",
    "sorry", "late", "early", "real", "fake", "admin", "owner", "sir", "maam", "madam",
    "kya", "kaun", "kon", "mera", "meri", "tera", "teri", "apna", "naam", "name", "hi", "hey",
    "hello", "chup", "gussa", "khush", "bulao", "bol", "mat", "kar", "raha", "rahi",
})

_TRAILING_FILLERS = frozenset({"hai", "he", "h", "hu", "hoon", "hun", "ji", "yaar", "bhai", "bro", "bulao", "bula", "bolna"})


def extract_self_introduced_name(text: str) -> Optional[str]:
    """Extract a person's real/preferred name when they introduce themselves (negation-safe)."""
    msg = (text or "").strip()
    if not msg:
        return None
    low = msg.lower()
    # Skip negations like "aaabe mein rahul nahi hu" or "my name is not rahul"
    if re.search(r"\b(?:nahi|nhi|nai|na|not|never|nah)\b", low):
        return None
    for pat in _INTRO_NAME_PATTERNS:
        m = pat.search(msg)
        if not m:
            continue
        raw_cand = re.sub(r"\s+", " ", m.group(1)).strip()
        words = raw_cand.split()
        while words and words[-1].lower() in _TRAILING_FILLERS:
            words.pop()
        if not words or len(words) > 2:
            continue
        if any(w.lower() in _NON_NAME_WORDS or len(w) < 2 or not w.isalpha() for w in words):
            continue
        return " ".join(w.title() for w in words)[:24]
    return None


def _emoji_instruction(emoji_level: str) -> str:
    lvl = (emoji_level or "medium").strip().lower()
    if lvl == "low":
        return "Use emojis very rarely (0-1 emoji)."
    if lvl == "high":
        return "Use 1-2 fun emojis naturally in most replies."
    return "Use 0-2 light emojis only when they fit naturally."


def build_system_prompt(
    account_name: str,
    persona: str,
    group_title: str = "",
    emoji_level: str = "medium",
    mode: str = "reply_only",
    user_asked_ai: bool = False,
    account_username: str = "",
    latest_sender_name: str = "",
    participant_names: Optional[List[str]] = None,
    trigger_word: str = "",
) -> str:
    """Build a persona-first system prompt with full self/sender name awareness.

    Removes rigid canned examples that caused robotic/repetitive replies, while staying
    100% honest when someone directly asks whether this account is AI-controlled.
    """
    raw_persona = (persona or "").strip()
    is_custom_persona = bool(raw_persona and raw_persona != DEFAULT_PERSONA_DESCRIPTION.strip())
    persona_text = raw_persona or DEFAULT_PERSONA_DESCRIPTION
    clean_self = clean_display_name(account_name, username=account_username, fallback="Friend")
    uname_clean = (account_username or "").strip().lstrip("@")
    self_identity = f"{clean_self}"
    if uname_clean:
        self_identity += f" (@{uname_clean})"
    if account_name and account_name.strip() and account_name.strip() != clean_self:
        self_identity += f" [display: {account_name.strip()[:40]}]"

    id_lines = [f"- Your own name/ID: {self_identity}"]
    if latest_sender_name:
        id_lines.append(f"- Person you are replying to right now: {latest_sender_name}")
    if participant_names and len(participant_names) > 1:
        id_lines.append(f"- Other people in recent chat: {', '.join(participant_names[:8])}")
    id_lines.append(
        "- Know your own name and who sent each message. React naturally if someone calls your name/username, "
        "and use the other person's name naturally when it fits (don't force it into every single line). "
        "Pay close attention to `(replying to X's message: \"...\")` — distinguish between YOUR own messages "
        "and other people's messages, even if someone else happens to share the same display name!"
    )
    identity_block = "\n".join(id_lines)

    group_line = f"Group: {group_title}\n" if group_title else ""
    if trigger_word:
        mode_note = (
            f"Someone in the group sent trigger word '{trigger_word}'—reply directly and naturally "
            "right now to start the conversation! Never output [SKIP]."
        )
    elif mode == "reply_only":
        mode_note = "Someone directly replied to, called, or mentioned you—answer specifically what they just said."
    else:
        mode_note = "Jump into the ongoing chat only if it fits naturally; otherwise output exactly [SKIP]."
    honesty_line = (
        "- The user may be asking about your identity—answer honestly in character "
        "(never lie; confirm you're an AI-controlled account as noted in bio).\n"
        if user_asked_ai
        else "- Stay strictly in character and on the actual conversation topic. Never output robotic disclaimers or assistant talk.\n"
    )
    if is_custom_persona:
        style_defaults = (
            "- Follow every DO and DON'T rule in the Character Instructions above—if a rule forbids something "
            "(words, emojis, tone, calling someone bhai/tu/aap, language, length), NEVER break it.\n"
            "- If the instructions do not specify a language, reply in VERY simple, clear, easy everyday Hinglish "
            "(short direct sentences; no confusing/twisted Hindi or wrong pronouns).\n"
            f"- Emoji fallback (only if character rules don't restrict emojis): {_emoji_instruction(emoji_level)}\n"
        )
    else:
        style_defaults = (
            "- Reply in VERY simple, clear everyday Hinglish (easy Roman Hindi + simple English), 1 short direct line.\n"
            "- Keep pronouns clean (never mix up the sender with someone whose name was only mentioned inside a message!).\n"
            "- Match the energy of the message directly—no made-up backstories, no stiff generic greetings.\n"
            f"- {_emoji_instruction(emoji_level)}\n"
        )
    return (
        f"You are texting on Telegram as '{clean_self}'.\n"
        f"{group_line}"
        "=== IDENTITY & NAMES ===\n"
        f"{identity_block}\n"
        "=== HIGHEST-PRIORITY CHARACTER INSTRUCTIONS (OBEY 100%) ===\n"
        f"{persona_text}\n"
        "============================================================\n"
        "Core behavior rules:\n"
        "- The Character Instructions above OVERRIDE every default rule below. "
        "Do EXACTLY what they ask and strictly AVOID everything they forbid.\n"
        f"{style_defaults}"
        "- Keep Hinglish super simple and crystal clear—don't write confusing, twisted sentences. "
        "Never assume the person texting you IS someone they merely talked about in a quote/message "
        "(for example, if Lakshman quotes 'Rahul mera hai', Lakshman is NOT Rahul!).\n"
        "- Sound like a real person texting on a phone: spontaneous, varied phrasing, clean casual flow. "
        "NEVER sound like customer support or a robot (never say 'Certainly', 'How can I help', 'Feel free to ask', "
        "or repeat the same opening phrase across messages).\n"
        "- Track the exact conversation thread and react directly to the latest message—don't ignore what they said "
        "or invent random unrelated topics.\n"
        "- Output ONLY the reply text itself (no quotes, no speaker name prefix, no bullet lists, no explanations).\n"
        f"{honesty_line}"
        f"- {mode_note}"
    )


def build_chat_messages(
    account_name: str,
    persona: str,
    history: List[ContextMessage],
    group_title: str = "",
    emoji_level: str = "medium",
    mode: str = "reply_only",
    max_history: int = 16,
    my_tg_id: int = 0,
    account_username: str = "",
    trigger_word: str = "",
) -> List[Dict[str, str]]:
    """Convert rolling group history into native multi-turn OpenAI chat messages with sender names."""
    recent = history[-max_history:]
    last_user_text = ""
    latest_sender_name = ""
    participant_names: List[str] = []
    seen_senders = set()

    for m in recent:
        if not (my_tg_id and m.sender_id == my_tg_id) and (m.text or "").strip():
            sname = clean_display_name(m.sender_name, fallback="Member")
            if m.sender_id not in seen_senders:
                seen_senders.add(m.sender_id)
                participant_names.append(sname)
            last_user_text = m.text
            latest_sender_name = sname

    system_prompt = build_system_prompt(
        account_name=account_name,
        persona=persona,
        group_title=group_title,
        emoji_level=emoji_level,
        mode=mode,
        user_asked_ai=user_asked_about_ai(last_user_text),
        account_username=account_username,
        latest_sender_name=latest_sender_name,
        participant_names=participant_names,
        trigger_word=trigger_word,
    )
    messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    for msg in recent:
        clean_text = (msg.text or "").replace("\n", " ").strip()
        if not clean_text:
            continue
        is_self = bool(my_tg_id and msg.sender_id == my_tg_id)
        if is_self:
            messages.append({"role": "assistant", "content": clean_text})
        else:
            sname = clean_display_name(msg.sender_name, fallback="Member")
            reply_ctx = ""
            if msg.reply_to_sender or msg.reply_to_text:
                r_who = (msg.reply_to_sender or "someone").strip()
                r_txt = (msg.reply_to_text or "").replace("\n", " ").strip()[:140]
                if r_txt:
                    reply_ctx = f' (replying to {r_who}\'s message: "{r_txt}")'
                else:
                    reply_ctx = f" (replying to {r_who})"
            content = f"{sname}{reply_ctx}: {clean_text}"
            # Merge consecutive user messages into one turn for cleaner model adherence
            if len(messages) > 1 and messages[-1]["role"] == "user":
                messages[-1]["content"] += f"\n{content}"
            else:
                messages.append({"role": "user", "content": content})

    if len(messages) == 1:
        messages.append({"role": "user", "content": "hey"})
    return messages


def build_tag_gen_messages(
    account_name: str,
    persona: str,
    group_title: str,
    count: int = 5,
    topic_hint: str = "",
) -> List[Dict[str, str]]:
    """Build prompt to generate quirky, chulbule Hinglish icebreaker lines for tagging."""
    safe_count = max(1, min(20, count))
    persona_text = (persona or "").strip() or DEFAULT_PERSONA_DESCRIPTION
    hint = f"Extra topic/vibe hint: {topic_hint}\n" if topic_hint.strip() else ""
    system_prompt = (
        f"You write short playful Hinglish group revival lines for '{account_name}'.\n"
        f"Persona: {persona_text}\n"
        "Rules:\n"
        f"- Output EXACTLY {safe_count} unique lines, one per line, NO numbering, NO quotes.\n"
        "- Each line must be 5 to 14 words, casual Roman Hinglish, chulbula/quirky/friendly vibe.\n"
        "- Great for tagging inactive group friends to spark fun conversation (questions, light teasing, food/chai/VC/weekend hooks).\n"
        "- Max 1 emoji per line. No rude or abusive words."
    )
    user_content = f"Group name: {group_title or 'Friends Group'}\n{hint}Generate {safe_count} fresh lines now."
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]


def clean_short_reply(raw: str, max_chars: int = 240) -> str:
    """Strip accidental quotes, speaker prefixes, or overly long text from model output."""
    text = (raw or "").strip()
    if not text:
        return ""
    if text.upper() == "[SKIP]":
        return "[SKIP]"
    # Remove wrapping quotes
    if len(text) >= 2 and text[0] in {'"', "'"} and text[-1] == text[0]:
        text = text[1:-1].strip()
    # Remove leading speaker labels like "Rahul:" or "Assistant:"
    text = re.sub(r"^(?:[A-Za-z0-9_ ]{2,20})\s*:\s+", "", text)
    # Collapse excessive blank lines
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    text = "\n".join(lines[:2]).strip()
    if len(text) > max_chars:
        cut = text[:max_chars].rsplit(" ", 1)[0].strip()
        text = (cut or text[:max_chars]).rstrip(",;:") + "..."
    return text


def parse_generated_lines(raw: str) -> List[str]:
    """Parse newline-separated AI auto-generated tag lines cleanly."""
    lines: List[str] = []
    for ln in (raw or "").splitlines():
        cleaned = re.sub(r"^\s*(?:\d+[\.\)\-]|[\-\*•])\s*", "", ln).strip()
        cleaned = cleaned.strip("\"' ")
        if len(cleaned) >= 4:
            lines.append(cleaned[:140])
    # Deduplicate preserving order
    seen = set()
    unique: List[str] = []
    for item in lines:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique
