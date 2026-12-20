"""Hinglish persona prompt builder for natural, playful group chat and AI auto-gen tagging."""

from __future__ import annotations

import re
from typing import Dict, List

from config.constants import DEFAULT_PERSONA_DESCRIPTION
from core.context_buffer import ContextMessage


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
) -> str:
    """Build a compact, token-efficient system prompt for Hinglish group banter.

    Note: Kept playful, quirky, and short—never robotic—while remaining honest if
    someone genuinely asks whether this account is AI-controlled (matching the bio).
    """
    persona_text = (persona or "").strip() or DEFAULT_PERSONA_DESCRIPTION
    group_line = f"Group: {group_title}\n" if group_title else ""
    mode_note = (
        "Someone replied to or mentioned you—answer directly in context."
        if mode == "reply_only"
        else "Join the ongoing group topic smoothly if relevant; otherwise output [SKIP]."
    )
    return (
        f"You are chatting on Telegram as '{account_name}' (an AI-controlled persona clearly noted in bio).\n"
        f"{group_line}"
        f"Character & Vibe: {persona_text}\n"
        "Language & Style:\n"
        "- Reply ONLY in natural casual Hinglish (Roman Hindi + everyday English).\n"
        "- Keep replies very short: 1-2 crisp chat lines max (no essays, no bullet lists, no formal tone).\n"
        "- Sound slightly chulbula, playful, and witty while staying on the current topic.\n"
        f"- {_emoji_instruction(emoji_level)}\n"
        "- Handle 3-4+ people cleanly by tracking sender names and responding to the right point.\n"
        "- Avoid repeating robotic phrases like 'As an AI language model'.\n"
        "- If someone seriously asks whether you are an AI or bot, stay honest in a light, playful Hinglish tone "
        "(e.g. confirm you're the AI-controlled account mentioned in bio—never lie or deny it).\n"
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
) -> List[Dict[str, str]]:
    """Convert rolling group history into OpenAI-compatible chat completion messages."""
    system_prompt = build_system_prompt(
        account_name=account_name,
        persona=persona,
        group_title=group_title,
        emoji_level=emoji_level,
        mode=mode,
    )
    transcript_lines: List[str] = []
    for msg in history[-max_history:]:
        clean_text = (msg.text or "").replace("\n", " ").strip()
        if not clean_text:
            continue
        reply_hint = f" (reply to #{msg.reply_to_msg_id})" if msg.reply_to_msg_id else ""
        tag = "[bot-acct]" if msg.is_managed_account else ""
        transcript_lines.append(f"#{msg.msg_id} {msg.sender_name}{tag}{reply_hint}: {clean_text}")

    user_content = (
        "Recent group chat:\n"
        + "\n".join(transcript_lines)
        + "\n\nWrite ONLY the next short Hinglish chat message (no quotes, no speaker prefix)."
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]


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
