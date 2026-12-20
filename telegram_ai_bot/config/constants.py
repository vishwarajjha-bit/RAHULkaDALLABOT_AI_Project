"""Reusable constants, templates, emojis, speed profiles, and 100+ dynamic Hinglish lines."""

from __future__ import annotations

from typing import Dict, List, Tuple

# Telegram system / anonymous IDs to always skip during tagging and AI replies
SYSTEM_USER_IDS = frozenset({1087968824, 777000, 136817688})

# Anti-ban smart delay ranges (min_sec, max_sec)
SPEED_MODES: Dict[str, Tuple[float, float]] = {
    "slow": (1.5, 6.0),
    "medium": (0.8, 3.0),
    "fast": (0.5, 1.5),
}

# Pre-made tagging templates
TAG_TEMPLATES: Dict[str, str] = {
    "gm": "Good Morning sabko! Uth gaye ya abhi tak kambal me chhupe ho?",
    "gn": "Good Night everyone! Sone se pehle ek chhota sa attendance laga do.",
    "hbd": "Happy Birthday ji! Party kab de rahe ho ye batao bas.",
    "ann": "Suno sab! Thoda dhyan idhar do, group me kuch zaroori baat chal rahi hai.",
}

# Ghost / Emoji Tag Mode icons (reused from bot_dfa7b305.py)
TAG_EMOJIS: List[str] = [
    "🦊", "🦁", "🐼", "🐨", "🐯", "🐸", "🐵", "🦄", "🐝", "🦋",
    "🐞", "🐢", "🐬", "🐳", "🦖", "🦩", "🦚", "🦜", "🦢", "🦉",
    "🐺", "🐱", "🐶", "🐹", "🐰", "🐻", "🦥", "🦦", "🦨", "⚡",
    "🔥", "✨", "🌟", "💫", "💎", "👑", "🎯", "🚀", "🛸", "🎮",
    "🎧", "🎸", "🎭", "🎨", "🎪", "🎡", "🎢", "🌈", "🍀", "☕",
]

# 100+ Dynamic Hinglish group revival / VC invitation messages (reused & polished)
DYNAMIC_MESSAGES: List[str] = [
    "Kaha ho tum, kitne din baad mile, jaldi aao vc pe!",
    "Oye suno na, jaldi aao na!",
    "Family ki mehfil tumhare bina adhuri hai, jaldi aao.",
    "Kab se wait kar rahe hain, aa jao na vc pe.",
    "Bahut din ho gaye baat kiye, aao thodi gup-shup karte hain.",
    "Yaar kahan gayab ho, ek baar group me aao.",
    "VC pe aao, sab tumhara wait kar rahe hain.",
    "Kahan ho yaar, VC pe aao kuch zaroori baat karni hai.",
    "Aao yaar, vc pe thodi masti karte hain.",
    "Group ki jaan, jaldi se VC join karo!",
    "Miss kar rahe hain sab, aa jao online jaldi.",
    "Suno, free ho toh VC pe aao jaldi.",
    "Bhai VC pe aa, bohot maza aayega!",
    "Tumhare bina VC pheeka pheeka lag raha hai, aao jaldi.",
    "Oye chup chap VC pe aa jao, bohot wait kara liya.",
    "Ek chota sa VC session ho jaye? Aa jao yaar.",
    "Sab aa gaye hain, bas tumhari kami hai VC pe.",
    "Kitna bhaaw khaoge, aa jao group me!",
    "Darshan do prabhu, VC pe intezaar ho raha hai tumhara.",
    "Aa jao yaar, bohot din se aawaz nahi suni tumhari.",
    "Boring lag raha hai, VC join karo thodi masti karte hain.",
    "Akele akele kahan busy ho? Aao sabke sath baitho.",
    "Jaldi online aao, mehfil jam rahi hai VC pe!",
    "Oye hero, kahan chhupe ho? VC pe aao.",
    "Sote rahoge ya VC pe bhi aane ka plan hai?",
    "Tumhara hi topic chal raha tha, jaldi aao sunne.",
    "Bina tumhare group ki energy down hai, aao jaldi!",
    "Kahan busy ho aaj kal? Ek baar VC pe toh aao.",
    "Aao thodi der baat karte hain, fresh feel hoga.",
    "Jaldi se VC pe aao, ek mast kissa sunana hai.",
    "Yaar tumhare bina game ka maza nahi, VC me aao.",
    "Sab yaad kar rahe hain tumhe, jaldi aao!",
    "Kuch der ke liye hi sahi, par VC join kar lo.",
    "Aao yaar, purani baatein yaad karte hain.",
    "Bohot miss kiya tumko, aa jao na group me.",
    "Oye nakhre mat dikha, chup chap VC join kar.",
    "Chalo uth jao aur jaldi se group me aao.",
    "Aao aao, tumhara hi wait ho raha tha yahan.",
    "VC ki rounak wapas le aao, jaldi aao!",
    "Bhai urgent chai-paani gossip hai, jaldi aa.",
    "Kaise ho? Aao thoda haal chaal puchte hain ek dusre ka.",
    "Kaha gayab ho bhai?",
    "Jaldi online aao, group pukaar raha hai!",
    "Group me itna sannata kyu hai bhai?",
    "Koi zinda hai yahan?",
    "Kuch toh bolo mere bhai.",
    "Aaj kal bade busy lag rahe ho.",
    "Bina message kiye kaise reh lete ho?",
    "Online ho ya sirf lurk kar rahe ho?",
    "Bhai, kya haal chaal?",
    "Badi jaldi aagaye (sarcasm)!",
    "Chalo ab message bhi kar do.",
    "Sirf read mat karo, type bhi karo.",
    "Tumhara hi intezar tha.",
    "Aao bhai, mehfil sajate hain.",
    "Kahan busy ho aaj kal?",
    "Lagta hai naya phone le liya.",
    "Kuch naya sunao yaar.",
    "Bas seen chhodoge ya message bhi karoge?",
    "So gaye kya sab?",
    "Kitna busy rehte ho yaar!",
    "Ek message toh banta hai.",
    "Bhaiya ji smile!",
    "Bade dino baad darshan hue.",
    "Kidhar ho boss?",
    "Aao kabhi haveli pe (group me)!",
    "Tumhare bina group adhura hai.",
    "Jaldi aao, bohot baatein karni hai.",
    "Kahan chup ke baithe ho?",
    "Group tumhara hi hai, sharmao mat.",
    "Reply karne me paise lagte hain kya?",
    "Darshan durlabh ho gaye tumhare.",
    "Kahan khoye ho khayalo me?",
    "Subah ho gayi, uth jao!",
    "Kya chal raha hai life me?",
    "Chalo thodi charcha karein.",
    "Kaise ho mere dost?",
    "Lagta hai hume bhool gaye.",
    "Kahan ho mere sher?",
    "Aaj kal dikhte nahi ho.",
    "Thoda waqt group ko bhi de do.",
    "Chalo attendance lagao sab!",
    "Kahan ghum rahe ho?",
    "Aaj ki taaza khabar kya hai?",
    "Suno suno suno, jaldi aao!",
    "Bohot sannata hai, kuch shor machao.",
    "Aao yaar, bore ho rahe hain.",
    "Kya haal hai tumhare?",
    "Message karne me aalas kyu?",
    "Group ki shaan, kahan ho tum.",
    "Jaldi se darshan do.",
    "Kuch toh raham karo, reply karo.",
    "Lagta hai blanket me lock ho gaye.",
    "Kahan ho, dhoondh rahe hain sab.",
    "Itni shanti kyu hai bhai?",
    "Aao thodi hansi-mazaak karein.",
    "Din kaisa gaya tumhara?",
    "Ek random sawal: chai ya coffee?",
    "Aaj sab chup kyu hain, exam chal rahe hain kya?",
    "Suno ek baat batao, dinner me kya khaya aaj?",
]

# Default chulbula/playful Hinglish persona preset
DEFAULT_PERSONA_DESCRIPTION = (
    "Chulbula, playful, thoda atpata aur friendly Hinglish vibe. "
    "Chhote-chhote 1-2 line ke casual messages bhejta hai, light emojis use karta hai, "
    "aur ongoing topic me naturally masti ke saath baat karta hai."
)

# Sub-admin assignable permissions
ADMIN_PERMISSIONS: List[Tuple[str, str]] = [
    ("accounts", "Manage Accounts"),
    ("personas", "Edit Personas"),
    ("groups", "Assign Groups"),
    ("tagger", "Tagging & Revive"),
    ("dm", "DM Auto-Replies"),
    ("backup", "Backup & Logs"),
    ("admins", "Manage Sub-Admins"),
]

# AI Mode options per (account, group)
AI_MODES: Dict[str, str] = {
    "reply_only": "Reply / Mention Only (Recommended)",
    "active": "Active Topic Chat",
    "paused": "Paused",
}

# Realistic typing speed bounds (seconds)
TYPING_CHARS_PER_SEC = 7.5
MIN_TYPING_DELAY = 1.2
MAX_TYPING_DELAY = 6.0
