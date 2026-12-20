"""Async OpenAI-compatible client for APInex (https://api.apinex.bond/v1)."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Dict, List, Optional

try:
    import httpx
except ImportError:  # pragma: no cover - allows stdlib-only unit tests
    httpx = None  # type: ignore[assignment]

from config.constants import DYNAMIC_MESSAGES
from core.context_buffer import ContextMessage
from .prompts import (
    build_chat_messages,
    build_tag_gen_messages,
    clean_short_reply,
    contains_ai_self_reference,
    parse_generated_lines,
    user_asked_about_ai,
)

logger = logging.getLogger(__name__)


class APInexError(RuntimeError):
    """Raised when the APInex gateway returns an unrecoverable error."""


class APInexClient:
    """Thin async client for APInex chat completions."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        tag_model: Optional[str] = None,
        timeout_seconds: float = 25.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.tag_model = (tag_model or model).strip()
        self.timeout_seconds = timeout_seconds
        self._http: Optional[httpx.AsyncClient] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and "your-key-here" not in self.api_key.lower())

    async def _get_client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                timeout=self.timeout_seconds,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._http

    async def close(self) -> None:
        if self._http is not None and not self._http.is_closed:
            await self._http.aclose()
            self._http = None

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.85,
        max_tokens: int = 140,
        retries: int = 2,
    ) -> str:
        if not self.is_configured:
            raise APInexError("APINEX_API_KEY is not configured in .env")

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": (model or self.model),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        client = await self._get_client()
        last_error: Optional[Exception] = None

        for attempt in range(retries + 1):
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 429:
                    retry_after = resp.headers.get("Retry-After", "").strip()
                    body_preview = resp.text[:250]
                    # Do not burn extra quota on multi-second RPM caps (e.g., APInex 5 RPM "Retry in 19s")
                    long_wait = False
                    if retry_after.isdigit() and int(retry_after) > 5:
                        long_wait = True
                    elif "retry in" in body_preview.lower() or "per minute" in body_preview.lower():
                        long_wait = True
                    if long_wait or attempt >= retries:
                        raise APInexError(f"AI API HTTP 429: {body_preview}")
                    await asyncio.sleep(1.5 * (attempt + 1))
                    continue
                if resp.status_code in {500, 502, 503, 504} and attempt < retries:
                    await asyncio.sleep(1.2 * (attempt + 1))
                    continue
                if resp.status_code >= 400:
                    raise APInexError(f"AI API HTTP {resp.status_code}: {resp.text[:250]}")
                data = resp.json()
                choices = data.get("choices") or []
                if not choices:
                    raise APInexError("AI API returned empty choices")
                content = (choices[0].get("message") or {}).get("content", "")
                if isinstance(content, list):
                    content = " ".join(
                        part.get("text", "") for part in content if isinstance(part, dict)
                    )
                return str(content).strip()
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt < retries:
                    await asyncio.sleep(0.8 * (attempt + 1))
                    continue
        raise APInexError(f"AI API request failed: {last_error}")

    async def generate_group_reply(
        self,
        account_name: str,
        persona: str,
        history: List[ContextMessage],
        group_title: str = "",
        emoji_level: str = "medium",
        mode: str = "reply_only",
        my_tg_id: int = 0,
        account_username: str = "",
        trigger_word: str = "",
    ) -> str:
        """Generate a short, natural Hinglish reply based on recent chat context."""
        messages = build_chat_messages(
            account_name=account_name,
            persona=persona,
            history=history,
            group_title=group_title,
            emoji_level=emoji_level,
            mode=mode,
            my_tg_id=my_tg_id,
            account_username=account_username,
            trigger_word=trigger_word,
        )
        raw = await self.chat_completion(
            messages=messages,
            model=self.model,
            temperature=0.8,
            max_tokens=120,
        )
        cleaned = clean_short_reply(raw)

        # If nobody asked about AI/bot identity, retry once if a small model blurts an off-topic AI disclaimer
        last_user_text = next(
            (m.text for m in reversed(history) if not (my_tg_id and m.sender_id == my_tg_id) and (m.text or "").strip()),
            "",
        )
        if cleaned and not user_asked_about_ai(last_user_text) and contains_ai_self_reference(cleaned):
            retry_msgs = list(messages) + [
                {"role": "assistant", "content": cleaned},
                {
                    "role": "user",
                    "content": "Rewrite that in character without off-topic disclaimers.",
                },
            ]
            raw_retry = await self.chat_completion(
                messages=retry_msgs,
                model=self.model,
                temperature=0.72,
                max_tokens=100,
            )
            retried = clean_short_reply(raw_retry)
            if retried and not contains_ai_self_reference(retried):
                return retried
            return ""
        return cleaned

    async def generate_tag_lines(
        self,
        account_name: str,
        persona: str,
        group_title: str,
        count: int = 8,
        topic_hint: str = "",
    ) -> List[str]:
        """Generate quirky Hinglish icebreaker lines for tagging, with safe dynamic fallback."""
        if not self.is_configured:
            return random.sample(DYNAMIC_MESSAGES, k=min(count, len(DYNAMIC_MESSAGES)))
        try:
            messages = build_tag_gen_messages(
                account_name=account_name,
                persona=persona,
                group_title=group_title,
                count=count,
                topic_hint=topic_hint,
            )
            raw = await self.chat_completion(
                messages=messages,
                model=self.tag_model,
                temperature=0.95,
                max_tokens=320,
            )
            parsed = parse_generated_lines(raw)
            if parsed:
                return parsed
        except Exception as exc:
            logger.warning("AI auto-gen tag lines failed, falling back to dynamic list: %s", exc)
        return random.sample(DYNAMIC_MESSAGES, k=min(count, len(DYNAMIC_MESSAGES)))
