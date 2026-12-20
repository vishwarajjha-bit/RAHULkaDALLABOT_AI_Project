"""Hinglish persona prompt builder for natural, playful group chat and AI auto-gen tagging."""

from __future__ import annotations

import re
from typing import Dict, List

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
) -> str:
    """Build a crisp, natural Hinglish system prompt that stays on-topic.

    Stays 100% honest when someone asks whether this account is AI-controlled,
    without unnecessarily mentioning 'AI' during normal casual banter.
    """
    persona_text = (persona or "").strip() or DEFAULT_PERSONA_DESCRIPTION
    group_line = f"Group: {group_title}\n" if group_title else ""
    mode_note = (
        "Someone directly replied to or mentioned you—respond specifically to what they just said."
        if mode == "reply_only"
        else "Join the ongoing chat naturally only if it fits; otherwise output exactly [SKIP]."
    )
    honesty_line = (
        "- The user may be asking about your identity—answer honestly in light casual Hinglish "
        "(never lie; confirm you're an AI-controlled account as noted in bio).\n"
        if user_asked_ai
        else "- Stay strictly on the current conversation topic with no meta disclaimers or random off-topic lines.\n"
    )
    return (
        f"You are texting casually on Telegram as '{account_name}'.\n"
        f"{group_line}"
        f"Persona & Vibe: {persona_text}\n"
        "How real friends text here (follow strictly):\n"
        "- Match the user's exact message and context. Reply directly to what they just said—never jump to random unrelated topics (no made-up exams, science gangs, or random backstories).\n"
        "- Write clean, natural casual Hinglish (Roman Hindi + everyday English). No broken typos (like 'hru'), no formal Hindi, no stiff generic English like 'hey guys how's it going'.\n"
        "- Keep it super short: 1 punchy line (usually 3-14 words). No essays, no bullet points, no quotes.\n"
        "- Stay gender-consistent with your persona and mirror the user's tone (warm/playful/teasing). If someone calls out your wording (e.g. 'bhai kyu bol rahi' or 'tu tu mat kar'), laugh it off and react to THAT exact point like a real person.\n"
        f"- {_emoji_instruction(emoji_level)}\n"
        f"{honesty_line}"
        "- Examples of natural tone:\n"
        "  User: 'hello' -> 'hey, kya scene hai?'\n"
        "  User: 'mast apna batao' -> 'bas chill chal raha hai, tu bata'\n"
        "  User: 'so ja' -> 'arre itni jaldi? neend hi nahi aa rahi'\n"
        "  User: 'bhai kyu bol rahi' -> 'arre galti se nikal gaya 😂 sorry ji'\n"
        "  User: 'tu tu mat kar' -> 'acha baba aap hi sahi, boliye kya haal hai 😄'\n"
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
) -> List[Dict[str, str]]:
    """Convert rolling group history into native multi-turn OpenAI chat messages."""
    recent = history[-max_history:]
    last_user_text = ""
    for m in reversed(recent):
        if not (my_tg_id and m.sender_id == my_tg_id) and (m.text or "").strip():
            last_user_text = m.text
            break

    system_prompt = build_system_prompt(
        account_name=account_name,
        persona=persona,
        group_title=group_title,
        emoji_level=emoji_level,
        mode=mode,
        user_asked_ai=user_asked_about_ai(last_user_text),
    )
    messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

    # Track whether multiple distinct people are talking so we only prefix names when needed
    non_self_senders = {
        m.sender_id
        for m in recent
        if not (my_tg_id and m.sender_id == my_tg_id) and (m.text or "").strip()
    }
    multi_user = len(non_self_senders) > 1

    for msg in recent:
        clean_text = (msg.text or "").replace("\n", " ").strip()
        if not clean_text:
            continue
        is_self = bool(my_tg_id and msg.sender_id == my_tg_id)
        if is_self:
            messages.append({"role": "assistant", "content": clean_text})
        else:
            content = f"{msg.sender_name}: {clean_text}" if multi_user else clean_text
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
