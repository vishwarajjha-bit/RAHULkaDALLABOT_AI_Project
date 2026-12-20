import asyncio
import os
import re
import json
import time
import random
import datetime
from telethon import TelegramClient, events, Button as _BaseButton
from telethon.sessions import StringSession
from telethon.tl import types as _tl_types
from telethon.tl.types import (
    InputPeerChannel, InputPeerChat, ChannelParticipantsAdmins,
    UserStatusOnline, UserStatusRecently, UserStatusLastWeek,
    UserStatusLastMonth, UserStatusEmpty
)

KeyboardButtonStyle = getattr(_tl_types, "KeyboardButtonStyle", None)

# --- TELEGRAM API RGB BUTTON STYLE WRAPPER (Safe across all Telethon versions) ---
# Supported native styles (Layer 224+ / Bot API 9.4+):
#   "danger"  -> Red   (KeyboardButtonStyle(bg_danger=True))
#   "success" -> Green (KeyboardButtonStyle(bg_success=True))
#   "primary" -> Blue  (KeyboardButtonStyle(bg_primary=True))
def _build_button_style(style_name):
    if KeyboardButtonStyle is None or not style_name:
        return None
    s = str(style_name).strip().lower()
    try:
        if s == "danger":
            return KeyboardButtonStyle(bg_danger=True)
        elif s == "success":
            return KeyboardButtonStyle(bg_success=True)
        elif s == "primary":
            return KeyboardButtonStyle(bg_primary=True)
    except Exception:
        return None
    return None

def _auto_rgb_style(text, data=None, is_url=False):
    t = str(text or "").lower()
    d = data.decode("utf-8", errors="ignore").lower() if isinstance(data, (bytes, bytearray)) else str(data or "").lower()

    danger_keys = (
        "❌", "🛑", "🚫", "🗑", "⚠️", "🔴", "➖",
        "stop", "cancel", "clear", "delete", "del", "remove", "rem",
        "ban", "turn off", "reset", "logout", "wrong", "disable",
        "high risk", "off", "रद्द", "रोकें", "बातिल", "बंद", "गलत", "भुल", "বাতিল", "বন্ধ"
    )
    success_keys = (
        "✅", "🟢", "➕", "🚀", "♻️", "💾", "🎁", "🔑", "🛡️",
        "start", "confirm", "submit", "yes", "verify", "verified", "check",
        "login", "add", "approve", "save", "turn on", "revive", "restore",
        "unlimited", "safe", "best", "redeem", "join", "active", "extend",
        "हां", "शुरू", "सत्यापित", "হ্যাঁ", "শুরু", "লগইন"
    )

    if any(k in t for k in danger_keys) or any(k in d for k in ("stop", "cancel", "clear", "del", "rem", "ban", "turn_off", "reset", "logout", "disable", "batch_1")):
        if d == "batch_10":
            return "success"
        if "auto-del:" in t and "off" not in t:
            return "success"
        if "auto-pin: on" in t:
            return "success"
        return "danger"

    if any(k in t for k in success_keys) or any(k in d for k in ("confirm", "submit", "check_join", "login", "turn_on", "restore", "save", "add", "unlim", "batch_3", "batch_5", "batch_10")):
        return "success"

    return "primary"

def _apply_style(btn, chosen_style):
    style_obj = _build_button_style(chosen_style)
    if style_obj is not None:
        inner = getattr(btn, "button", None)
        if inner is not None and hasattr(inner, "style"):
            try:
                inner.style = style_obj
            except Exception:
                pass
    return btn

class Button:
    @staticmethod
    def inline(text, data=None, style=None):
        if data is None:
            data = text.encode("utf-8")
        elif isinstance(data, str):
            data = data.encode("utf-8")
        chosen_style = style or _auto_rgb_style(text, data=data)
        try:
            return _BaseButton.inline(text, data=data, style=chosen_style)
        except TypeError:
            return _apply_style(_BaseButton.inline(text, data=data), chosen_style)

    @staticmethod
    def url(text, url=None, style=None):
        chosen_style = style or _auto_rgb_style(text, is_url=True)
        try:
            return _BaseButton.url(text, url=url, style=chosen_style)
        except TypeError:
            return _apply_style(_BaseButton.url(text, url=url), chosen_style)

    @staticmethod
    def text(text, resize=None, single_use=None, selective=None, style=None):
        chosen_style = style or _auto_rgb_style(text)
        try:
            return _BaseButton.text(text, resize=resize, single_use=single_use, selective=selective, style=chosen_style)
        except TypeError:
            return _apply_style(_BaseButton.text(text, resize=resize, single_use=single_use, selective=selective), chosen_style)

    @staticmethod
    def clear():
        return _BaseButton.clear()

    @staticmethod
    def force_reply(single_use=None, selective=None, placeholder=None):
        return _BaseButton.force_reply(single_use=single_use, selective=selective, placeholder=placeholder)

if KeyboardButtonStyle is None:
    print("⚠️ Notice: Installed Telethon version does not include KeyboardButtonStyle (Layer 224+). Buttons will work normally; upgrade Telethon to Layer 224+ for RGB colors.")
from telethon.errors import (
    FloodWaitError, SessionPasswordNeededError, PhoneNumberInvalidError, 
    PhoneCodeInvalidError, PhoneCodeExpiredError, UserDeactivatedBanError,
    PeerIdInvalidError, MessageNotModifiedError
)

# --- CONFIGURATION ---
BOT_TOKEN = "9153119586:AAF31qIGDF8XjNaCO1WiHJJGb1izVsirry0"
API_ID = 33709797
API_HASH = "2809b61b85e01d0db5f2d2749bc38186"

OWNER_USERNAME = "@LakshmanX"
SUPER_OWNER_ID = 8710593064  # The Main Boss

REGISTRY_FILE = "users_registry.json"
SHUTDOWN_CODE = "7872"

# Anti-Ban Smart Delay Ranges (Min, Max seconds)
SPEED_MODES = {
    "slow": (0.5, 6.0),
    "medium": (0.5, 3.0),
    "fast": (0.5, 1.5)
}

# Client Initialization
bot = TelegramClient('master_bot_session', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# --- EMOJI LIST FOR GHOST / EMOJI TAGGING MODE ---
TAG_EMOJIS = [
    "🦊", "🦁", "🐼", "🐨", "🐯", "🐸", "🐵", "🦄", "🐝", "🦋",
    "🐞", "🐢", "🐬", "🐳", "🦖", "🦩", "🦚", "🦜", "🦢", "🦉",
    "🐺", "🐱", "🐶", "🐹", "🐰", "🐻", "🐻‍❄️", "🦥", "🦦", "🦨",
    "⚡", "🔥", "✨", "🌟", "💫", "💎", "👑", "🎯", "🚀", "🛸",
    "🎮", "🎧", "🎸", "🎭", "🎨", "🎪", "🎡", "🎢", "🌈", "🍀"
]

# --- DYNAMIC 100+ TAGGING MESSAGES (VC, FAMILY & FRIENDSHIP VIBE) ---
DYNAMIC_MESSAGES = [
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
    "Tumhare bina VC sika sika lag raha hai, aao jaldi.",
    "Oye chup chap VC pe aa jao, bohot wait kara liya.",
    "Ek chota sa VC session ho jaye? Aa jao yaar.",
    "Sab aa gaye hain, bas tumhari kami hai VC pe.",
    "Kitna bhaaw khaoge, aa jao group me!",
    "Darshan do prabhu, VC pe intezaar ho raha hai tumhara.",
    "Aa jao yaar, bohot din se aawaz nahi suni tumhari.",
    "Boring lag raha hai, VC join karo thodi bakchodi karte hain.",
    "Akele akele kahan busy ho? Aao sabke sath baitho.",
    "Jaldi online aao, party chal rahi hai VC pe!",
    "Oye hero, kahan chhupe ho? VC pe aao.",
    "Sote rahoge ya VC pe bhi aane ka plan hai?",
    "Tumhara hi topic chal raha tha, jaldi aao sunne.",
    "Bina tumhare group ki energy down hai, aao jaldi!",
    "Kahan busy ho aaj kal? Ek baar VC pe toh aao.",
    "Aao thodi der baat karte hain, fresh feel hoga.",
    "Jaldi se VC pe aao, ek mast kissa sunana hai.",
    "Yaar tumhare bina game ka maza nahi, VC me aao.",
    "Sab pagla rahe hain tumhare bina, jaldi aao!",
    "Kuch der ke liye hi sahi, par VC join kar lo.",
    "Aao yaar, purani baatein yaad karte hain.",
    "Bohot miss kiya tumko, aa jao na group me.",
    "Oye nakhre mat dikha, chup chap VC join kar.",
    "Chalo uth jao aur jaldi se group me aao.",
    "Aao aao, tumhara hi wait ho raha tha yahan.",
    "VC ki rounak wapas le aao, jaldi aao!",
    "Bhai bohot urgent hai, jaldi VC pe mil.",
    "Kaise ho? Aao thoda haal chaal puchte hain ek dusre ka.",
    "Kaha gayab ho bhai?", "Jaldi online aao, group pukaar raha hai!",
    "Group me itna sannata kyu hai bhai?", "Koi zinda hai yahan?", 
    "Kuch toh bolo mere bhai.", "Aaj kal bade busy lag rahe ho.", 
    "Bina message kiye kaise reh lete ho?", "Zinda ho ya nikal liye?", 
    "Bhai, kya haal chaal?", "Badi jaldi aagaye (sarcasm)!",
    "Chalo ab message bhi kar do.", "Sirf read mat karo, type bhi karo.",
    "Tumhara hi intezar tha.", "Aao bhai, mehfil sajate hain.",
    "Kahan busy ho aaj kal?", "Lagta hai naya phone le liya.",
    "Kuch naya sunao yaar.", "Bas zinda ho ya message bhi karoge?",
    "So gaye kya sab?", "Kitna busy rehte ho yaar!", "Ek message toh banta hai.",
    "Bhaiya ji smile!", "Bade dino baad darshan hue.", "Kidhar ho boss?",
    "Aao kabhi haveli pe (group me)!", "Tumhare bina group adhura hai.",
    "Jaldi aao, bohot kaam hai.", "Kahan chup ke baithe ho?",
    "Group tumhara hi hai, sharmao mat.", "Reply karne me paise lagte hain kya?",
    "Darshan durlabh ho gaye tumhare.", "Kahan khoye ho khayalo me?",
    "Subah ho gayi, uth jao!", "Kya chal raha hai life me?",
    "Chalo thodi charcha karein.", "Kaise ho mere dost?",
    "Lagta hai hume bhool gaye.", "Kahan ho mere sher?",
    "Aaj kal dikhte nahi ho.", "Thoda waqt group ko bhi de do.",
    "Zinda logo ki tarah behave karo.", "Kahan ghum rahe ho?",
    "Aaj ki taja khabar kya hai?", "Suno suno suno, jaldi aao!",
    "Bohot sannata hai, kuch shor machao.", "Aao yaar, bore ho rahe hain.",
    "Kya haal hai tumhare?", "Message karne me aalas kyu?",
    "Group ki shaan, kahan ho tum.", "Jaldi se darshan do.",
    "Kuch toh raham karo, reply karo.", "Lagta hai kidnap ho gaye.",
    "Kahan ho, dhoondh rahe hain sab.", "Itni shanti kyu hai bhai?",
    "Aao thodi bakwas karein.", "Din kaisa gaya tumhara?"
]

DETAILED_HELP_TEXT = """📖 **Detailed Bot Usage Guide (Ultimate Pro Edition)**

Welcome to the Auto Tagger Master Bot! Here is everything you can do:

🚀 **1. Start Tagging**
Click this to tag members in your admin groups! 
• **⚡ Instant Group Cache:** Once your groups are scanned, you can go back and switch groups anytime in 0.1s without re-fetching!
• **📝 Templates:** Pre-made messages like "Good Morning", "Good Night", etc.
• **✨ Dynamic Message:** Auto-tags members with 100+ random VC & Group invites!
• **✍️ Custom Message:** Write your own custom text message.
• **🖼️ Media + Caption Tagging (👑 VIP / Premium Exclusive):** Send a Photo, Video, or GIF with a caption and tag members directly under your media post!
• **🎯 Smart Targets:**
  - 🌐 *All Members:* Everyone in the group.
  - 🟢 *Active Today:* Members recently online.
  - 😴 *Zombies:* Inactive members offline for weeks.
  - 📇 *Contacts:* Only people in your contacts.
  - 👑 *Admins:* Only group admins (Anonymous admins & bots are auto-skipped!).
• **🛡️ Anti-Ban Smart Delay & Typing Animation:**
  - Bot shows realistic *"typing..."* animation in the group before sending tags!
  - *Fast:* Random 0.5s – 1.5s delay
  - *Medium:* Random 0.5s – 3.0s delay
  - *Slow:* Random 0.5s – 6.0s delay
• **🔥 Multi-Tagging (Account Safety Feature):** Choose how many users to tag in a single message (1, 3, 5, 8, 10, or Custom). 
  *(⚠️ Warning: Tagging 1-by-1 sends too many messages and can trigger Telegram FloodWait/Temporary Limits. Always use Multi-Tagging like 5-in-1 to keep your ID 100% safe and tag 5x faster!)*
• **👻 Emoji Tag Mode (Ghost Ping):** Toggle this ON in the Multi-Tagging menu to tag members inside cute emojis (`🦊 🦁 🐼`) instead of showing long name lists!

🛠️ **2. Pro Tagging Controls (On Confirmation Screen)**
• **📌 Auto-Pin Message:** Automatically pins the first tagging announcement in the group with a loud notification!
• **🗑️ Auto-Delete (Clean Group Mode):** Automatically deletes all sent tag messages after **1 Minute** or **5 Minutes** once tagging finishes!
• **💬 Reply to Post:** Send a message link (e.g., `https://t.me/c/123456/789`) so all tags reply directly to that post!

⏰ **3. Schedule Tagging**
Set a timer (in minutes) and the bot will automatically tag your group later with all your chosen settings. *(Requires 3 Referrals OR VIP Access to unlock)*.

👤 **4. My Profile & Daily Limits**
Free users get **10 Tag Runs per day** (resets every 24h). Check your profile for total members tagged, referrals, and VIP expiry.

🔗 **5. Refer & Earn + Weekly Leaderboard Prize**
Share your unique referral link! 
• Every referral gives you **15 Hours of Unlimited VIP Tagging** + Schedule Tagging unlocked!
• 🏆 **Weekly Leaderboard:** Check the 'Refer & Earn' tab to see the Top Weekly Referrers and the special **Weekly Winner Prize** announced by the Admin!

🎁 **6. Redeem Gift**
Have a special promo code from the Owner? Click "Redeem Gift" to claim free VIP hours or Lifetime Unlimited Access!"""

LANG_TEXTS = {
    'hinglish': {
        'force_join': "⚠️ **Pehle hamare channels join karein!**\n\nBot ko use karne ke liye neeche diye gaye channels join karna zaroori hai.",
        'check_btn': "🔄 Verified / Check Again",
        'welcome': "👋 **Welcome to Auto Tagger Master Bot!**\n\nAap is bot ki madad se apne kisi bhi admin group mein members ko tag kar sakte hain.\n\n🔗 **Account Status:** {status}",
        'logout': "🔄 Logout / Re-login",
        'login': "🔑 Login With Phone",
        'owner': "👑 Owner / Support",
        'change_lang': "🌐 Change Language",
        'select_lang': "🌐 **Choose your preferred language / Apni bhasha chuniye:**",
        'enter_phone': "🔑 **Login Process (Step 1/3):**\n\nKripya apna **Phone Number** country code ke sath yahan bhejein (jaise: `+919876543210`):",
        'auth_phone': "⏳ **Authenticating Number...**\nTelegram server se connection banaya ja raha hai, kripya intezar karein...",
        'num_verified': "✅ **Number Verified!**",
        'wrong_num_btn': "❌ Wrong Number",
        'fetching_groups': "⏳ Aapke admin groups fetch kiye ja rahe hain, kripya intezar karein...",
        'no_groups': "❌ Aap kisi bhi group ke admin nahi hain!",
        'enter_msg': "✍️ **Custom Message Dalein:**\n\nAb aap is group ke liye apna custom message bhej sakte hain ya templates chune:",
        'target_select': "👥 **Target Selection:**\n\nKaise members ko tag karna chahte hain?",
        'select_speed': "⚡ **Select Tagging Speed (Anti-Ban Smart Delay):**",
        'speed_slow': "🐢 Slow (0.5s - 6s)",
        'speed_medium': "⚡ Medium (0.5s - 3s)",
        'speed_fast': "🚀 Fast (0.5s - 1.5s)",
        'confirm_title': "📋 **Confirmation & Pro Settings:**\n\n💬 **Message:** {msg}\n🎯 **Target:** {target}\n⚡ **Speed Mode:** {speed}\n🔥 **Users Per Msg:** {batch} ID(s)\n👻 **Emoji Mode:** {emoji_mode}\n🔢 **Max Limit:** {limit} tags\n📌 **Auto-Pin First Msg:** {autopin}\n🗑️ **Auto-Delete Tags:** {autodel}\n💬 **Reply To Post:** {reply_to}\n\nNeeche diye gaye buttons se Pro Options customize karein ya Tagging shuru karein:",
        'yes_start': "✅ Yes, Start Tagging",
        'cancel': "❌ Cancel",
        'tag_started': "🚀 **Tagging Shuru Ho Chuki Hai!**",
        'stop_btn': "🛑 STOP TAGGING",
        'stopped_alert': "🛑 Tagging rokne ki request bhej di gayi hai!",
        'stopped_msg': "🛑 **Tagging User Dwara Rok Di Gayi Hai!**",
        'complete_msg': "✅ **Tagging Complete!**\n\nKul {count} members ko successfully tag kar diya gaya hai.",
        'back': "🔙 Back",
        'main_menu': "🏠 Main Menu",
        'help_btn': "❓ Help & Guide",
        'help_text': DETAILED_HELP_TEXT,
        'services_off': "⚠️ **Bot is currently under maintenance!** Kripya kuch samay baad koshish karein.",
        'banned_msg': "🚫 **Aapko is bot ko use karne se ban kar diya gaya hai!**",
        'schedule_locked': "❌ **Feature Locked!**\n\nSchedule Tagging use karne ke liye aapko {needed} aur logo ko refer karna hoga (Ya VIP Gift redeem karein).\nKripya '🔗 Refer & Earn' use karein.",
        'all_mem': "All Members",
        'contacts_only': "Contacts Only",
        'admins_only': "Admins Only"
    },
    'hindi': {
        'force_join': "⚠️ **पहले हमारे चैनल जॉइन करें!**\n\nबॉट का उपयोग करने के लिए नीचे दिए गए चैनल जॉइन करना अनिवार्य है।",
        'check_btn': "🔄 सत्यापित करें / दोबारा जांचें",
        'welcome': "👋 **ऑटो टैगर मास्टर बॉट में आपका स्वागत है!**\n\nआप इस बॉट की मदद से अपने किसी भी एडमिन ग्रुप में सदस्यों को टैग कर सकते हैं।\n\n🔗 **अकाउंट स्थिति:** {status}",
        'logout': "🔄 लॉगआउट / री-लॉगिन",
        'login': "🔑 फोन नंबर से लॉगिन करें",
        'owner': "👑 मालिक / सहायता",
        'change_lang': "🌐 भाषा बदलें",
        'select_lang': "🌐 **अपनी पसंदीदा भाषा चुनें:**",
        'enter_phone': "🔑 **लॉगिन प्रक्रिया (चरण 1/3):**\n\nकृपया अपना **फोन नंबर** कंट्री कोड के साथ भेजें (जैसे: `+919876543210`):",
        'auth_phone': "⏳ **नंबर सत्यापित हो रहा है...**\nटेलीग्राम सर्वर से कनेक्ट किया जा रहा है, कृपया प्रतीक्षा करें...",
        'num_verified': "✅ **नंबर सत्यापित हो गया!**",
        'wrong_num_btn': "❌ गलत नंबर",
        'fetching_groups': "⏳ आपके एडमिन ग्रुप्स खोजे जा रहे हैं, कृपया प्रतीक्षा करें...",
        'no_groups': "❌ आप किसी भी ग्रुप के एडमिन नहीं हैं!",
        'enter_msg': "✍️ **कस्टम मैसेज लिखें:**\n\nअब आप इस ग्रुप के लिए अपना संदेश भेज सकते हैं:",
        'target_select': "👥 **टारगेट चयन:**\n\nकिन्हें टैग करना चाहते हैं?",
        'select_speed': "⚡ **टैगिंग की गति चुनें (Anti-Ban Delay):**",
        'speed_slow': "🐢 धीमा (0.5s - 6s)",
        'speed_medium': "⚡ मध्यम (0.5s - 3s)",
        'speed_fast': "🚀 तेज (0.5s - 1.5s)",
        'confirm_title': "📋 **पुष्टि और प्रो सेटिंग्स:**\n\n💬 **संदेश:** {msg}\n🎯 **लक्ष्य:** {target}\n⚡ **गति:** {speed}\n🔥 **प्रति मैसेज टैग:** {batch} ID(s)\n👻 **इमोजी मोड:** {emoji_mode}\n🔢 **सीमा:** {limit} टैग\n📌 **ऑटो-पिन:** {autopin}\n🗑️ **ऑटो-डिलीट:** {autodel}\n💬 **पोस्ट रिप्लाई:** {reply_to}\n\nक्या आप टैगिंग शुरू करना चाहते हैं?",
        'yes_start': "✅ हां, टैगिंग शुरू करें",
        'cancel': "❌ रद्द करें",
        'tag_started': "🚀 **टैगिंग शुरू हो गई है!**",
        'stop_btn': "🛑 टैगिंग रोकें",
        'stopped_alert': "🛑 टैगिंग रोकने का अनुरोध भेजा गया!",
        'stopped_msg': "🛑 **टैगिंग उपयोगकर्ता द्वारा रोक दी गई है!**",
        'complete_msg': "✅ **टैगिंग पूर्ण!**\n\nकुल {count} सदस्यों को सफलतापूर्वक टैग कर दिया गया है।",
        'back': "🔙 वापस",
        'main_menu': "🏠 मुख्य मेनू",
        'help_btn': "❓ सहायता गाइड",
        'help_text': DETAILED_HELP_TEXT,
        'services_off': "⚠️ **बॉट वर्तमान में रखरखाव (Maintenance) के अधीन है!**",
        'banned_msg': "🚫 **आपको इस बॉट का उपयोग करने से प्रतिबंधित कर दिया गया है!**",
        'schedule_locked': "❌ **सुविधा लॉक है!**\n\nशेड्यूल टैगिंग का उपयोग करने के लिए आपको {needed} और लोगों को रेफर करना होगा (या VIP गिफ्ट क्लेम करें)।\nकृपया '🔗 Refer & Earn' का उपयोग करें।",
        'all_mem': "सभी सदस्य",
        'contacts_only': "केवल कांटेक्ट",
        'admins_only': "केवल एडमिन"
    },
    'english': {
        'force_join': "⚠️ **Please join our channels first!**\n\nJoining the channels below is required to use this bot.",
        'check_btn': "🔄 Verified / Check Again",
        'welcome': "👋 **Welcome to Auto Tagger Master Bot!**\n\nYou can tag members in any of your admin groups using this bot.\n\n🔗 **Account Status:** {status}",
        'logout': "🔄 Logout / Re-login",
        'login': "🔑 Login With Phone",
        'owner': "👑 Owner / Support",
        'change_lang': "🌐 Change Language",
        'select_lang': "🌐 **Choose your preferred language:**",
        'enter_phone': "🔑 **Login Process (Step 1/3):**\n\nPlease send your **Phone Number** with country code (e.g., `+919876543210`):",
        'auth_phone': "⏳ **Authenticating Number...**\nConnecting to Telegram server, please wait...",
        'num_verified': "✅ **Number Verified!**",
        'wrong_num_btn': "❌ Wrong Number",
        'fetching_groups': "⏳ Fetching your admin groups, please wait...",
        'no_groups': "❌ You are not an admin in any group!",
        'enter_msg': "✍️ **Enter Custom Message:**\n\nNow send your custom message for this group:",
        'target_select': "👥 **Target Selection:**\n\nSelect target members format:",
        'select_speed': "⚡ **Select Tagging Speed (Anti-Ban Smart Delay):**",
        'speed_slow': "🐢 Slow (0.5s - 6s)",
        'speed_medium': "⚡ Medium (0.5s - 3s)",
        'speed_fast': "🚀 Fast (0.5s - 1.5s)",
        'confirm_title': "📋 **Confirmation & Pro Settings:**\n\n💬 **Message:** {msg}\n🎯 **Target:** {target}\n⚡ **Speed:** {speed}\n🔥 **Users Per Msg:** {batch} ID(s)\n👻 **Emoji Mode:** {emoji_mode}\n🔢 **Max Limit:** {limit} tags\n📌 **Auto-Pin First Msg:** {autopin}\n🗑️ **Auto-Delete Tags:** {autodel}\n💬 **Reply To Post:** {reply_to}\n\nCustomize Pro Options below or click Start Tagging:",
        'yes_start': "✅ Yes, Start Tagging",
        'cancel': "❌ Cancel",
        'tag_started': "🚀 **Tagging Started!**",
        'stop_btn': "🛑 STOP TAGGING",
        'stopped_alert': "🛑 Stop request sent!",
        'stopped_msg': "🛑 **Tagging Stopped by User!**",
        'complete_msg': "✅ **Tagging Complete!**\n\nSuccessfully tagged {count} members.",
        'back': "🔙 Back",
        'main_menu': "🏠 Main Menu",
        'help_btn': "❓ Help & Guide",
        'help_text': DETAILED_HELP_TEXT,
        'services_off': "⚠️ **Bot is currently under maintenance!**",
        'banned_msg': "🚫 **You are banned from using this bot!**",
        'schedule_locked': "❌ **Feature Locked!**\n\nYou need to refer {needed} more user(s) to unlock Schedule Tagging (Or claim a VIP Gift Code).\nPlease use '🔗 Refer & Earn'.",
        'all_mem': "All Members",
        'contacts_only': "Contacts Only",
        'admins_only': "Admins Only"
    },
    'bengali': {
        'force_join': "⚠️ **প্রথমে আমাদের চ্যানেল জয়েন করুন!**\n\nবট ব্যবহার করতে নিচের চ্যানেলগুলো জয়েন করা আবশ্যক।",
        'check_btn': "🔄 যাচায় করুন / পুনরায় পরীক্ষা করুন",
        'welcome': "👋 **অটো ট্যাগিং মাস্টার বটে আপনাকে স্বাগতম!**\n\nআপনি এই বটের মাধ্যমে আপনার যেকোনো অ্যাডমিন গ্রুপের মেম্বারদের ট্যাগ করতে পারবেন।\n\n🔗 **একাউন্ট স্ট্যাটাস:** {status}",
        'logout': "🔄 লগআউট / পুনরায় লগইন",
        'login': "🔑 ফোন নম্বর দিয়ে লগইন করুন",
        'owner': "👑 মালিক / সহায়তা",
        'change_lang': "🌐 ভাষা পরিবর্তন করুন",
        'select_lang': "🌐 **আপনার পছন্দসই ভাষা নির্বাচন করুন:**",
        'enter_phone': "🔑 **লগইন প্রক্রিয়া (ধাপ ১/৩):**\n\nঅনুগ্রহ করে কান্ট্রি কোড সহ আপনার **ফোন নম্বর** পাঠান (যেমন: `+919876543210`):",
        'auth_phone': "⏳ **নম্বর যাচাই করা হচ্ছে...**\nটেলিগ্রাম সার্ভারের সাথে সংযোগ করা হচ্ছে, অপেক্ষা করুন...",
        'num_verified': "✅ **নম্বর যাচাই সম্পন্ন!**",
        'wrong_num_btn': "❌ ভুল নম্বর",
        'fetching_groups': "⏳ আপনার অ্যাডমিন গ্রুপ খোঁজা হচ্ছে, অপেক্ষা করুন...",
        'no_groups': "❌ আপনি কোনো গ্রুপের অ্যাডমিন নন!",
        'enter_msg': "✍️ **কাস্টম মেসেজ লিখুন:**\n\nএখন এই গ্রুপের জন্য আপনার কাস্টম বার্তাটি পাঠান:",
        'target_select': "👥 **টার্গেট নির্বাচন:**\n\nকাদের ট্যাগ করতে চান নির্বাচন করুন:",
        'select_speed': "⚡ **ট্যাগিং স্পিড সিলেক্ট করুন (Anti-Ban Delay):**",
        'speed_slow': "🐢 ধীর (0.5s - 6s)",
        'speed_medium': "⚡ মাঝারি (0.5s - 3s)",
        'speed_fast': "🚀 দ্রুত (0.5s - 1.5s)",
        'confirm_title': "📋 **নিশ্চিতকরণ বিবরণ:**\n\n💬 **মেসেজ:** {msg}\n🎯 **টার্গেট:** {target}\n⚡ **স্পিড:** {speed}\n🔥 **প্রতি মেসেজে ট্যাগ:** {batch} ID(s)\n👻 **ইমোজি মোড:** {emoji_mode}\n🔢 **সীমা:** {limit} ট্যাগ\n📌 **অটো-পিন:** {autopin}\n🗑️ **অটো-ডিলিট:** {autodel}\n💬 **রিপ্লাই পোস্ট:** {reply_to}\n\nআপনি কি ট্যাগিং শুরু করতে চান?",
        'yes_start': "✅ হ্যাঁ, ট্যাগিং শুরু করুন",
        'cancel': "❌ বাতিল করুন",
        'tag_started': "🚀 **Tagging Shuru Ho Chuki Hai!**",
        'stop_btn': "🛑 ট্যাগিং বন্ধ করুন",
        'stopped_alert': "🛑 ট্যাগিং থামানোর অনুরোধ পাঠানো হয়েছে!",
        'stopped_msg': "🛑 **ব্যবহারকারী দ্বারা ট্যাগিং থামানো হয়েছে!**",
        'complete_msg': "✅ **ট্যাগিং সম্পন্ন!**\n\nমোট {count} জন মেম্বারকে সফলভাবে ট্যাগ করা হয়েছে।",
        'back': "🔙 ফিরে যান",
        'main_menu': "🏠 প্রধান মেনু",
        'help_btn': "❓ সহায়তা নির্দেশিকা",
        'help_text': DETAILED_HELP_TEXT,
        'services_off': "⚠️ **বট বর্তমানে রক্ষণাবেক্ষণের (Maintenance) অধীনে আছে!**",
        'banned_msg': "🚫 **আপনাকে এই বটটি ব্যবহার করা থেকে নিষিদ্ধ করা হয়েছে!**",
        'schedule_locked': "❌ **ফিচার লক করা আছে!**\n\nSchedule Tagging ব্যবহার করতে আপনাকে আরও {needed} জন ব্যবহারকারীকে রেফার করতে হবে (বা VIP গিফট রিডিম করুন)।\nদয়া করে '🔗 Refer & Earn' ব্যবহার করুন।",
        'all_mem': "সকল সদস্য",
        'contacts_only': "শুধুমাত্র কন্টাক্ট",
        'admins_only': "শুধুমাত্র অ্যাডমিন"
    }
}

# --- PERSISTENT REGISTRY SYSTEM (JSON STORAGE) ---
all_started_users = set()
banned_users = set()
force_channels = ["@Also_Shadow"]
bad_words = []
approved_users = set()
sub_admins = {}  
admin_skip_fsub = set() 
referrals = {}            
unlimited_until = {}      
daily_tags = {}           
total_tags_global = {}    
active_schedules = {}     
gift_codes = {}           
user_sessions = {}        # Stores full session & auth details
user_metadata = {}        # Stores user profile metadata for Owner report
weekly_referrals = {"week": "", "counts": {}} # Tracks weekly leaderboard referrals
leaderboard_prizes = {
    "hinglish": "🎁 Is hafte ke #1 Referrer ko milega **7 Days FREE VIP Unlimited Access**!",
    "hindi": "🎁 इस हफ्ते के #1 रेफरर को मिलेगा **7 दिन का मुफ्त VIP अनलिमिटेड एक्सेस**!",
    "english": "🎁 This week's #1 Referrer will win **7 Days of FREE VIP Unlimited Access**!",
    "bengali": "🎁 এই সপ্তাহের #1 রেফারার পাবেন **৭ দিনের ফ্রি VIP আনলিমিটেড অ্যাক্সেস**!"
}

bot_services_active = True
log_channel_id = None
backup_interval_mins = 0  # 0 means disabled; controlled via Admin Panel

def load_registry():
    global all_started_users, banned_users, force_channels, bad_words, approved_users, sub_admins, SUPER_OWNER_ID
    global referrals, unlimited_until, daily_tags, total_tags_global, gift_codes, log_channel_id, user_sessions, user_metadata, backup_interval_mins
    global weekly_referrals, leaderboard_prizes
    if os.path.exists(REGISTRY_FILE):
        try:
            with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                all_started_users = set(data.get("started_users", []))
                banned_users = set(data.get("banned_users", []))
                force_channels = data.get("force_channels", ["@Also_Shadow"])
                bad_words = data.get("bad_words", [])
                approved_users = set(data.get("approved_users", []))
                sub_admins = {str(k): list(v) for k, v in data.get("sub_admins", {}).items()}
                
                referrals = data.get("referrals", {})
                unlimited_until = data.get("unlimited_until", {})
                daily_tags = data.get("daily_tags", {})
                total_tags_global = data.get("total_tags_global", {})
                gift_codes = data.get("gift_codes", {})
                log_channel_id = data.get("log_channel_id")
                user_sessions = data.get("user_sessions", {})
                user_metadata = data.get("user_metadata", {})
                backup_interval_mins = data.get("backup_interval_mins", 0)
                weekly_referrals = data.get("weekly_referrals", {"week": "", "counts": {}})
                loaded_prizes = data.get("leaderboard_prizes", {})
                if loaded_prizes:
                    leaderboard_prizes.update(loaded_prizes)
                
                stored_owner = data.get("super_owner_id")
                if stored_owner: SUPER_OWNER_ID = stored_owner
                return
        except Exception as e:
            print(f"Registry Load Error: {e}")
    force_channels = ["@Also_Shadow"]

def save_registry():
    try:
        data = {
            "started_users": list(all_started_users),
            "banned_users": list(banned_users),
            "force_channels": force_channels,
            "bad_words": bad_words,
            "approved_users": list(approved_users),
            "sub_admins": sub_admins,
            "super_owner_id": SUPER_OWNER_ID,
            "referrals": referrals,
            "unlimited_until": unlimited_until,
            "daily_tags": daily_tags,
            "total_tags_global": total_tags_global,
            "gift_codes": gift_codes,
            "log_channel_id": log_channel_id,
            "user_sessions": user_sessions,
            "user_metadata": user_metadata,
            "backup_interval_mins": backup_interval_mins,
            "weekly_referrals": weekly_referrals,
            "leaderboard_prizes": leaderboard_prizes
        }
        with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Registry Save Error: {e}")

load_registry()

user_states = {}
temp_clients = {}
temp_data = {}
active_tagging = {}
user_lang = {}

def is_user_premium(user_id):
    if user_id == SUPER_OWNER_ID or str(user_id) in sub_admins or int(user_id) in approved_users:
        return True
    return unlimited_until.get(str(user_id), 0) > time.time()

def get_current_week_key():
    now = datetime.datetime.now()
    yr, wk, _ = now.isocalendar()
    return f"{yr}-W{wk}"

def get_text(user_id, key, **kwargs):
    lang = user_lang.get(str(user_id), 'hinglish')
    text = LANG_TEXTS.get(lang, LANG_TEXTS['hinglish']).get(key, LANG_TEXTS['hinglish'].get(key, ""))
    return text.format(**kwargs) if kwargs else text

async def send_new_log(action_tag, user_id, desc="", group_id=None, group_name=None, logged_id=None, logged_name=None):
    if not log_channel_id: return
    dt = datetime.datetime.now().strftime("%b %d %H:%M:%S")
    u_name = "User"
    try:
        entity = await bot.get_entity(user_id)
        u_name = entity.first_name or "User"
    except: pass
    
    u_link = f"[{user_id}](tg://user?id={user_id})"
    log_text = f"**Log**\n{action_tag}\n• **Bot User:** {u_name} {u_link}\n"
    
    if logged_id: log_text += f"• **Session Account:** {logged_name} `[{logged_id}]`\n"
    if group_id:
        g_name = group_name or "Unknown Group"
        log_text += f"• **Group:** —__{g_name}__ !!\n`[{group_id}]`\n"
    if desc: log_text += f"• **Details:** {desc}\n"
    log_text += f"• **Date:** {dt}\n#id{user_id}"
    
    try: await bot.send_message(log_channel_id, log_text, parse_mode='md')
    except: pass

async def check_and_prompt_fsub(event, user_id, edit=False):
    if user_id in admin_skip_fsub: return True
    not_joined = []
    for ch_entry in force_channels:
        try:
            ch_id = int(ch_entry.split('|')[0].strip()) if '|' in ch_entry else ch_entry.strip()
            if not await bot.get_permissions(ch_id, user_id): not_joined.append(ch_entry)
        except: not_joined.append(ch_entry)
            
    if not not_joined: return True 

    buttons = []
    for ch in not_joined[:5]:
        if '|' in ch:
            buttons.append([Button.url("📢 Join Private Channel", ch.split('|', 1)[1].strip())])
        else:
            buttons.append([Button.url(f"📢 Join {ch}", f"https://t.me/{ch.replace('@', '')}")])
            
    buttons.append([Button.inline(get_text(user_id, 'check_btn'), data=b"check_join")])
    if user_id == SUPER_OWNER_ID or str(user_id) in sub_admins:
        buttons.append([Button.inline("⏭️ Skip F-Sub (Admin Only)", data=b"skip_fsub")])

    msg = get_text(user_id, 'force_join')
    try:
        if edit and hasattr(event, 'edit'): await event.edit(msg, buttons=buttons)
        else: await event.respond(msg, buttons=buttons)
    except: await event.respond(msg, buttons=buttons)
    return False

def generate_progress_bar(current, total, length=10):
    if total == 0: return f"[{'░' * length}] 0%"
    percent = min(1.0, float(current) / total)
    arrow = '█' * int(round(percent * length))
    spaces = '░' * (length - len(arrow))
    return f"[{arrow}{spaces}] {int(round(percent * 100))}%"

async def notify_all_users_startup():
    await bot.catch_up()
    await asyncio.sleep(2)
    success_broadcast = 0
    startup_msg = (
        "🚀 **We are back / Bot is now running fine.** ✨\n\n"
        "🔄 Kripya bot ko dubara se **/start** dabayein (Please click /start again) "
        "taaki aapka session aur saare naye features properly refresh ho sakein!"
    )
    for uid in list(all_started_users):
        try:
            await bot.send_message(uid, startup_msg)
            success_broadcast += 1
        except: pass
    await send_new_log("✅ #SYSTEM_START", SUPER_OWNER_ID, desc=f"Bot restarted successfully. Startup broadcast sent to {success_broadcast} users.")

# --- Helper to Generate Owner TXT Report ---
def create_owner_report_file(filename, is_super_owner=True):
    active_sessions_count = len(user_sessions)
    total_active_users = len(all_started_users)
    with open(filename, "w", encoding="utf-8") as f:
        if is_super_owner:
            f.write("====================================================\n")
            f.write("     MASTER BOT SUPER OWNER REPORT (FULL DATA)      \n")
            f.write("====================================================\n\n")
            f.write(f"• Generated On: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"• Total Started Users: {total_active_users}\n")
            f.write(f"• Active Logged Sessions: {active_sessions_count}\n\n")
            
            f.write("----------------------------------------------------\n")
            f.write(" [ CATEGORY 1: LOGGED IN ACCOUNTS (FULL CREDENTIALS) ]\n")
            f.write("----------------------------------------------------\n")
            for idx, (uid, info) in enumerate(user_sessions.items(), 1):
                meta = user_metadata.get(str(uid), {})
                if isinstance(info, dict):
                    f.write(f"\n[{idx}] BOT USER ID: {uid}\n")
                    f.write(f"    • Bot User Name     : {meta.get('name', 'Unknown')} ({meta.get('username', 'None')})\n")
                    f.write(f"    • Phone Number      : {info.get('phone', 'Unknown')}\n")
                    f.write(f"    • 2FA Password      : {info.get('password', 'None')}\n")
                    f.write(f"    • Logged TG Account : {info.get('logged_name', 'Unknown')} [ID: {info.get('logged_id', 'Unknown')}] ({info.get('logged_username', 'None')})\n")
                    f.write(f"    • Login Timestamp   : {info.get('login_time', 'Unknown')}\n")
                    f.write(f"    • Total Tagged      : {total_tags_global.get(str(uid), 0)}\n")
                    f.write(f"    • Referrals Made    : {referrals.get(str(uid), 0)}\n")
                    f.write(f"    • Session String    : {info.get('session')}\n")
                else:
                    f.write(f"\n[{idx}] BOT USER ID: {uid} | Session Hash: {info}\n")
                    
            f.write("\n----------------------------------------------------\n")
            f.write(" [ CATEGORY 2: ALL REGISTERED BOT USERS METADATA ]\n")
            f.write("----------------------------------------------------\n")
            for uid in all_started_users:
                uid_s = str(uid)
                meta = user_metadata.get(uid_s, {})
                is_vip = "Yes" if unlimited_until.get(uid_s, 0) > time.time() else "No"
                f.write(
                    f"• ID: {uid_s} | Name: {meta.get('name', 'Unknown')} ({meta.get('username', 'None')}) | "
                    f"Joined: {meta.get('first_joined', 'N/A')} | Refs: {referrals.get(uid_s, 0)} | "
                    f"Tags: {total_tags_global.get(uid_s, 0)} | VIP: {is_vip}\n"
                )
        else:
            f.write("=== SUB-ADMIN USER REPORT (LIMITED DATA) ===\n\n")
            f.write(f"• Total Started Users Count: {total_active_users}\n")
            f.write(f"• Active Logged Sessions: {active_sessions_count}\n\n")
            f.write("[ REGISTERED USERS LIST ]\n")
            for uid in all_started_users:
                meta = user_metadata.get(str(uid), {})
                f.write(f"• User ID: {uid} | Name: {meta.get('name', 'Unknown')} | Tags: {total_tags_global.get(str(uid), 0)}\n")

# Dual File Backup (1. Human Readable TXT + 2. Bot Memory JSON)
async def send_backup_files(target_chat_id, caption_prefix="💾 **DUAL AUTO-BACKUP**"):
    if not target_chat_id: return
    dt = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_registry()
    try:
        report_file = f"Owner_Readable_Report_{int(time.time())}.txt"
        create_owner_report_file(report_file, is_super_owner=True)
        await bot.send_file(
            target_chat_id,
            report_file,
            caption=(
                f"{caption_prefix} **(Part 1/2: Owner Readable File)**\n\n"
                f"📊 **File:** `Owner_Readable_Report.txt`\n"
                f"💡 *Yeh file Owner ke padhne ke liye hai (Phones, 2FA Passwords, Sessions, Stats).*\n"
                f"🕒 **Time:** `{dt}`"
            )
        )
        os.remove(report_file)

        if os.path.exists(REGISTRY_FILE):
            await bot.send_file(
                target_chat_id,
                REGISTRY_FILE,
                caption=(
                    f"{caption_prefix} **(Part 2/2: Bot Memory File)**\n\n"
                    f"🧠 **File:** `users_registry.json` (A-to-Z Bot Memory)\n"
                    f"👥 **Users:** `{len(all_started_users)}` | 🟢 **Sessions:** `{len(user_sessions)}`\n"
                    f"♻️ *Agar kabhi VPS kharab ho jaye, toh Admin Panel -> Revive Memory me jaakar yeh file bot ko bhej dein!*\n"
                    f"🕒 **Time:** `{dt}`"
                )
            )
    except Exception as e:
        print(f"Backup Send Error: {e}")

async def auto_backup_loop():
    await asyncio.sleep(5)
    last_backup_ts = time.time()
    while True:
        await asyncio.sleep(15)
        if backup_interval_mins > 0:
            if time.time() - last_backup_ts >= (backup_interval_mins * 60):
                last_backup_ts = time.time()
                target = log_channel_id if log_channel_id else SUPER_OWNER_ID
                await send_backup_files(target, caption_prefix=f"💾 **SCHEDULED AUTO-BACKUP (Every {backup_interval_mins}m)**")
                if log_channel_id and SUPER_OWNER_ID and log_channel_id != SUPER_OWNER_ID:
                    try: await send_backup_files(SUPER_OWNER_ID, caption_prefix=f"💾 **OWNER COPY: AUTO-BACKUP ({backup_interval_mins}m)**")
                    except: pass

async def show_language_selector(event, edit=False):
    user_id = event.sender_id if hasattr(event, 'sender_id') else event.chat_id
    text = get_text(user_id, 'select_lang')
    buttons = [
        [Button.inline("🇮🇳 Hinglish", data=b"lang_hinglish"), Button.inline("🇮🇳 हिंदी (Hindi)", data=b"lang_hindi")],
        [Button.inline("🇬🇧 English", data=b"lang_english"), Button.inline("🇧🇩 বাংলা (Bengali)", data=b"lang_bengali")]
    ]
    try:
        if edit and hasattr(event, 'edit'): await event.edit(text, buttons=buttons)
        else: await event.respond(text, buttons=buttons)
    except MessageNotModifiedError: pass

def get_main_keyboard():
    return [
        [Button.text("🚀 Start Tagging", resize=True), Button.text("🏠 Main Menu", resize=True)],
        [Button.text("👤 My Profile", resize=True), Button.text("🔗 Refer & Earn", resize=True)],
        [Button.text("⏰ Schedule Tag", resize=True), Button.text("🎁 Redeem Gift", resize=True)]
    ]

async def show_main_menu(event, edit=False):
    user_id = event.sender_id if hasattr(event, 'sender_id') else event.chat_id
    is_logged_in = str(user_id) in user_sessions
    status_text = "🟢 Logged In" if is_logged_in else "🔴 Not Logged In"
    
    text = get_text(user_id, 'welcome', status=status_text)
    buttons = []
    if is_logged_in: buttons.append([Button.inline(get_text(user_id, 'logout'), data=b"logout")])
    else: buttons.append([Button.inline(get_text(user_id, 'login'), data=b"login_start")])
        
    buttons.append([Button.inline(get_text(user_id, 'help_btn'), data=b"open_help"), Button.inline(get_text(user_id, 'change_lang'), data=b"open_lang")])
    buttons.append([Button.url(get_text(user_id, 'owner'), f"https://t.me/{OWNER_USERNAME.replace('@','')}")])

    if user_id == SUPER_OWNER_ID or str(user_id) in sub_admins:
        buttons.append([Button.inline("👑 Open Admin Panel", data=b"open_admin_panel")])
    
    try:
        if edit and hasattr(event, 'edit'): await event.edit(text, buttons=buttons)
        else: await event.respond(text, buttons=buttons)
    except MessageNotModifiedError: pass

async def show_owner_panel(event, edit=True):
    user_id = event.sender_id if hasattr(event, 'sender_id') else event.chat_id
    perms = sub_admins.get(str(user_id), []) if user_id != SUPER_OWNER_ID else ["all"]
    
    def has_perm(p): return user_id == SUPER_OWNER_ID or p in perms or "all" in perms

    buttons = []
    row = []
    
    if has_perm("fsub"): row.append(Button.inline("📢 Manage F-Sub", data=b"admin_fsub"))
    if has_perm("bw"): row.append(Button.inline("🤬 Bad Words Filter", data=b"admin_bw"))
    if row: buttons.append(row); row = []
    
    if has_perm("app"): row.append(Button.inline("✅ Approved Users", data=b"admin_app"))
    if has_perm("users"): row.append(Button.inline("📊 Total Users", data=b"owner_users"))
    if row: buttons.append(row); row = []
    
    if has_perm("broadcast"): row.append(Button.inline("📢 Broadcast (Users)", data=b"owner_broadcast"))
    if user_id == SUPER_OWNER_ID: row.append(Button.inline("📢 Broadcast (Groups)", data=b"grp_broadcast_start"))
    if row: buttons.append(row); row = []
    
    if has_perm("ban"): row.append(Button.inline("🚫 Ban/Unban User", data=b"owner_ban_menu"))
    if has_perm("log"): row.append(Button.inline("🛠️ Log Channel", data=b"owner_log_menu"))
    if row: buttons.append(row); row = []

    if has_perm("gift"): row.append(Button.inline("🎁 Create Gift", data=b"admin_create_gift"))
    if has_perm("users"): row.append(Button.inline("🧹 Clean Dead Sessions", data=b"admin_clean_sessions"))
    if row: buttons.append(row); row = []

    if has_perm("gift") or user_id == SUPER_OWNER_ID:
        row.append(Button.inline("💎 Allot Direct Premium", data=b"admin_direct_vip"))
        row.append(Button.inline("🏆 Weekly Ref Prize", data=b"admin_ref_prize_menu"))
        buttons.append(row); row = []

    if has_perm("log") or user_id == SUPER_OWNER_ID:
        b_status = f"{backup_interval_mins}m" if backup_interval_mins > 0 else "OFF"
        buttons.append([Button.inline(f"💾 Backup & Restore ({b_status})", data=b"admin_backup_menu")])

    if user_id == SUPER_OWNER_ID:
        buttons.append([Button.inline("♻️ Revive / Restore Memory", data=b"owner_restore_memory")])
        toggle_btn = Button.inline("🛑 Turn Off Services", data=b"owner_turn_off") if bot_services_active else Button.inline("🟢 Turn On Services", data=b"owner_turn_on")
        buttons.append([toggle_btn])
        buttons.append([Button.inline("⚠️ Reset All Data", data=b"owner_reset_data"), Button.inline("👑 Transfer Ownership", data=b"owner_transfer")])

    if has_perm("add_admin"):
        buttons.append([Button.inline("👑 Manage Admins", data=b"manage_admins_menu")])
        
    buttons.append([Button.inline("🏠 Main Menu", data=b"main_menu")])
    
    role = "SUPER OWNER" if user_id == SUPER_OWNER_ID else "SUB-ADMIN"
    text = f"👑 **{role} CONTROL PANEL**\n\nSelect an administrative option below:"
    
    try:
        if edit and hasattr(event, 'edit'): await event.edit(text, buttons=buttons)
        else: await event.respond(text, buttons=buttons)
    except MessageNotModifiedError: pass

def get_generic_numpad(pad_type=""):
    keys = [
        [Button.inline("1", b"pad_1"), Button.inline("2", b"pad_2"), Button.inline("3", b"pad_3")],
        [Button.inline("4", b"pad_4"), Button.inline("5", b"pad_5"), Button.inline("6", b"pad_6")],
        [Button.inline("7", b"pad_7"), Button.inline("8", b"pad_8"), Button.inline("9", b"pad_9")],
        [Button.inline("❌ Clear", b"pad_clear"), Button.inline("0", b"pad_0"), Button.inline("✅ Submit", b"pad_submit")]
    ]
    if pad_type in ["GIFT_DURATION", "DIRECT_VIP_DURATION"]:
        keys.insert(3, [Button.inline("♾️ Unlimited (Lifetime)", b"pad_unlim")])
        
    keys.append([Button.inline("🏠 Cancel Action", b"main_menu")])
    return keys

def get_pad_msg(pad_type, val):
    display = " ".join(val) if val else "- - - - -"
    if pad_type == "OTP": return f"🛡️ **Security Alert Bypass Mode**\n\nNeeche diye gaye buttons ko click karke apna OTP dalein. Isse Telegram apka login block nahi karega!\n\n**OTP:**\n`{display}`"
    elif pad_type == "TAG_LIMIT": return f"🔢 **Total Tags Limit:**\n\nAapko total kitne members ko tag karna hai? (1 se 2000 tak)\n\n**Limit:**\n`{display}`"
    elif pad_type == "BATCH_SIZE": return f"🔥 **Custom Multi-Tagging Batch Size:**\n\nEk message me kitne members ko ek sath tag karna hai? (Recommended: 3 se 10, Max: 25)\n\n**IDs Per Message:**\n`{display}`"
    elif pad_type == "SHUTDOWN_AUTH": return f"🔐 **Security Check:**\n\nEnter the Secret Code to stop services:\n\n`{display}`"
    elif pad_type == "RESET_AUTH": return f"⚠️ **CRITICAL WARNING** ⚠️\n\nEnter Secret Code to FACTORY RESET the bot. ALL data (limits, referrals, subs) will be erased!\n\n`{display}`"
    elif pad_type == "GRP_BROADCAST_AUTH": return f"🔐 **Security Check:**\n\nEnter the Secret Code (`7872`) to confirm this massive Group Broadcast:\n\n`{display}`"
    elif pad_type == "SCHEDULE_TIME": return f"⏰ **Schedule Tagging:**\n\nKitne minute baad tagging shuru karni hai? (e.g. 10)\n\n**Delay (in mins):**\n`{display}`"
    elif pad_type == "GIFT_LIMIT": return f"🔢 **Gift Code Limit:**\n\nKitne users ye gift claim kar sakte hain?\n\n**Total Claim Limit:**\n`{display}`"
    elif pad_type == "GIFT_DURATION": return f"⏳ **Gift VIP Duration:**\n\nVIP access kitne ghante (hours) ke liye dena hai? (Lifetime ke liye Unlimited dabayein)\n\n**Duration (in Hours):**\n`{display}`"
    elif pad_type == "DIRECT_VIP_DURATION": return f"💎 **Direct Premium Duration:**\n\nIs user ko kitne ghante (Hours) ke liye VIP/Premium dena hai? (Lifetime ke liye Unlimited dabayein)\n\n**Duration (in Hours):**\n`{display}`"
    elif pad_type == "BACKUP_MINS": return f"⏱️ **Set Auto-Backup Interval (Minutes):**\n\nKitne MINUTES me ek baar backup files Log Channel pe upload honi chahiye?\n\n**Minutes:**\n`{display}`"
    elif pad_type == "BACKUP_HOURS": return f"⏳ **Set Auto-Backup Interval (Hours):**\n\nKitne GHANTE (Hours) me ek baar backup files Log Channel pe upload honi chahiye?\n\n**Hours:**\n`{display}`"
    return display

async def show_confirmation_menu(event, user_id, edit=True):
    d = temp_data.get(user_id, {})
    t_label = d.get("target_type", "all").upper()
    speed_label = d.get("speed", "medium").upper()
    batch_val = d.get("batch_size", 1)
    limit = d.get("limit", 100)
    em_mode = "ON 👻" if d.get("emoji_mode") else "OFF (Names)"
    
    pin_mode = "🟢 ON (Loud Pin)" if d.get("auto_pin") else "🔴 OFF"
    del_mins = d.get("auto_delete_mins", 0)
    del_label = f"🟢 After {del_mins} Min(s)" if del_mins > 0 else "🔴 OFF"
    rep_id = d.get("reply_to_msg_id")
    rep_label = f"🟢 Msg ID #{rep_id}" if rep_id else "🔴 Not Set"
    msg_preview = f"[🖼️ Media + Caption] {d.get('message', '')}" if d.get("media_msg_id") else d.get("message", "Hello")

    text = get_text(
        user_id, 'confirm_title',
        msg=msg_preview,
        target=t_label,
        speed=speed_label,
        batch=batch_val,
        emoji_mode=em_mode,
        limit=limit,
        autopin=pin_mode,
        autodel=del_label,
        reply_to=rep_label
    )

    start_btn_label = "⏰ Proceed to Set Schedule Timer" if d.get("is_schedule") else get_text(user_id, 'yes_start')
    start_btn_data = b"proceed_schedule_pad" if d.get("is_schedule") else b"confirm_tagging"

    buttons = [
        [
            Button.inline(f"📌 Auto-Pin: {'ON' if d.get('auto_pin') else 'OFF'}", data=b"tgl_autopin"),
            Button.inline(f"🗑️ Auto-Del: {f'{del_mins}m' if del_mins > 0 else 'OFF'}", data=b"tgl_autodel")
        ],
        [
            Button.inline(f"💬 Reply to Post ({'Set ✅' if rep_id else 'Set Link'})", data=b"set_reply_post")
        ],
        [Button.inline(start_btn_label, data=start_btn_data)],
        [
            Button.inline(get_text(user_id, 'back'), data=b"back_to_msg_step"),
            Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")
        ]
    ]
    if rep_id:
        buttons[1].append(Button.inline("❌ Clear Reply", data=b"clear_reply_post"))

    try:
        if edit and hasattr(event, 'edit'):
            await event.edit(text, buttons=buttons)
        else:
            await event.reply(text, buttons=buttons)
    except MessageNotModifiedError:
        pass

@bot.on(events.NewMessage(pattern=r'^/start(?: (.*))?$'))
async def start_handler(event):
    if not event.is_private: return
    user_id = event.sender_id

    if user_id in banned_users: return await event.respond(get_text(user_id, 'banned_msg'))

    # Save User Metadata for Owner Report
    try:
        sender = await event.get_sender()
        uid_s = str(user_id)
        if uid_s not in user_metadata:
            user_metadata[uid_s] = {
                "first_joined": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        user_metadata[uid_s]["name"] = f"{getattr(sender, 'first_name', '') or ''} {getattr(sender, 'last_name', '') or ''}".strip()
        user_metadata[uid_s]["username"] = f"@{sender.username}" if getattr(sender, 'username', None) else "None"
        user_metadata[uid_s]["last_active"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    except: pass

    payload = event.pattern_match.group(1)
    
    is_first_time = user_id not in all_started_users
    if is_first_time:
        all_started_users.add(user_id)
        if payload and payload.startswith("ref_"):
            ref_id = payload.split("_")[1]
            if ref_id != str(user_id):
                referrals[ref_id] = referrals.get(ref_id, 0) + 1
                curr_wk = get_current_week_key()
                if weekly_referrals.get("week") != curr_wk:
                    weekly_referrals["week"] = curr_wk
                    weekly_referrals["counts"] = {}
                weekly_referrals["counts"][ref_id] = weekly_referrals["counts"].get(ref_id, 0) + 1
                
                current_unlim = unlimited_until.get(ref_id, time.time())
                if current_unlim < time.time(): current_unlim = time.time()
                unlimited_until[ref_id] = current_unlim + (15 * 3600)
                try: 
                    await bot.send_message(int(ref_id), f"🎉 **New Referral Bonus!**\nSomeone joined using your link. You've earned 15 Hours of UNLIMITED VIP TAGGING!\n(This also unlocks Schedule Tagging & Media Tagging)")
                except: pass
        try: await bot.send_message(event.chat_id, "❤️"); await asyncio.sleep(1)
        except: pass

    save_registry()
    await send_new_log("📝 #SYSTEM_LOG", user_id, desc="Triggered /start command.")

    if not await check_and_prompt_fsub(event, user_id, edit=False): return
    if not bot_services_active and user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins: 
        return await event.respond(get_text(user_id, 'services_off'))

    await event.respond("✅ **Ready to Go!**\nUse the buttons below to continue.", buttons=get_main_keyboard())

    if str(user_id) not in user_lang: await show_language_selector(event)
    else: await show_main_menu(event)

async def resolve_user(text_input):
    text_input = text_input.strip()
    if "t.me/" in text_input:
        text_input = text_input.split("t.me/")[-1].split("/")[0].split("?")[0].strip()
    try:
        return str(int(text_input))
    except ValueError:
        clean_uname = text_input.lstrip("@").lower()
        for uid_s, meta in user_metadata.items():
            stored_u = meta.get("username", "").lstrip("@").lower()
            if stored_u and stored_u == clean_uname:
                return str(uid_s)
        try:
            entity = await bot.get_entity(text_input if text_input.startswith("@") else f"@{text_input}")
            return str(entity.id)
        except:
            return None

def check_daily_limit(user_id):
    if is_user_premium(user_id): return True
    uid_str = str(user_id)
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    user_daily = daily_tags.get(uid_str, {"date": today, "count": 0})
    if user_daily["date"] != today: user_daily = {"date": today, "count": 0}
    if user_daily["count"] >= 10: return False
    return True

def increment_daily_limit(user_id):
    if is_user_premium(user_id): return
    uid_str = str(user_id)
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    user_daily = daily_tags.get(uid_str, {"date": today, "count": 0})
    if user_daily["date"] != today: user_daily = {"date": today, "count": 0}
    user_daily["count"] += 1
    daily_tags[uid_str] = user_daily
    save_registry()

async def show_batch_selector(event, user_id):
    emoji_on = temp_data.get(user_id, {}).get("emoji_mode", False)
    emoji_btn_text = "👻 Emoji Tag Mode: 🟢 ON (Clean Emojis)" if emoji_on else "👻 Emoji Tag Mode: 🔴 OFF (Normal Names)"
    
    msg = (
        "🔥 **Select Tagging Mode (IDs Per Message):**\n\n"
        "⚠️ **SECURITY WARNING (Aapke Account Ki Safety Ke Liye):**\n"
        "Agar aap **1-by-1 (Single Tag)** karenge, toh bot har member ke liye alag message bhejega. "
        "Zyada messages lagatar bhejne se Telegram aapki ID par **Temporary Limit (FloodWait / Spam Block)** laga sakta hai!\n\n"
        "🛡️ **Safe & Recommended:** Hamesha **Multi-Tagging (3, 5, ya 10 IDs ek message mein)** chunein. "
        "Isse kam messages mein saare members tag ho jayenge, tagging 5x fast hogi, aur aapki **ID 100% SAFE rahegi!**\n\n"
        "👻 **Emoji Tag Mode:** Isko ON karne par members ke bade naam ki jagah cute emojis (`🦊 🦁 🐼`) mein tag jayega!"
    )
    buttons = [
        [Button.inline(emoji_btn_text, data=b"toggle_emoji_mode")],
        [Button.inline("⚠️ 1 ID (Single - High Risk)", data=b"batch_1")],
        [Button.inline("🛡️ 3 IDs (Safe)", data=b"batch_3"), Button.inline("🔥 5 IDs (Best & Safe)", data=b"batch_5")],
        [Button.inline("⚡ 8 IDs (Super Fast)", data=b"batch_8"), Button.inline("🚀 10 IDs (Max Safe)", data=b"batch_10")],
        [Button.inline("🔢 Custom Batch Size", data=b"batch_custom")],
        [Button.inline(get_text(user_id, 'back'), data=b"back_to_msg_step"), Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]
    ]
    try: await event.edit(msg, buttons=buttons)
    except MessageNotModifiedError: pass

@bot.on(events.CallbackQuery)
async def callback_handler(event):
    global SUPER_OWNER_ID, bot_services_active, log_channel_id, backup_interval_mins
    global all_started_users, banned_users, force_channels, bad_words, approved_users, sub_admins
    global referrals, unlimited_until, daily_tags, total_tags_global, gift_codes, user_sessions, active_tagging, user_metadata
    global weekly_referrals, leaderboard_prizes

    data = event.data
    user_id = event.sender_id

    if user_id in banned_users: return await event.answer(get_text(user_id, 'banned_msg'), alert=True)

    if data == b"check_join":
        if await check_and_prompt_fsub(event, user_id, edit=True):
            await event.answer("✅ Verification Successful!", alert=True)
            try: await event.edit("✅ **Verification Successful!**\n\nPlease type or click /start to load all bot features and refresh your session.")
            except MessageNotModifiedError: pass
        else: await event.answer("❌ Please join all channels first!", alert=True)
        return

    if data == b"skip_fsub":
        if user_id == SUPER_OWNER_ID or str(user_id) in sub_admins:
            admin_skip_fsub.add(user_id)
            await event.answer("✅ F-Sub Skipped for this session!", alert=True)
            if str(user_id) not in user_lang: await show_language_selector(event, edit=True)
            else: await show_main_menu(event, edit=True)
        return

    if data.startswith(b"pad_"):
        action = data.decode().split("_")[1]
        val = temp_data.get(user_id, {}).get("pad_input", "")
        pad_type = temp_data.get(user_id, {}).get("pad_type", "")
        
        if not pad_type: return await event.answer("⚠️ Session expired. Please try again.", alert=True)

        if action == "clear":
            temp_data[user_id]["pad_input"] = ""
            try: return await event.edit(get_pad_msg(pad_type, ""), buttons=get_generic_numpad(pad_type))
            except MessageNotModifiedError: pass
            
        elif action == "unlim":
            val = "999999"
            action = "submit"

        if action == "submit":
            if not val: return await event.answer("⚠️ Please enter a value!", alert=True)
            
            if pad_type == "OTP":
                if len(val) < 5: return await event.answer("⚠️ Complete OTP required!", alert=True)
                try: await event.edit("⏳ **Verifying OTP...**")
                except MessageNotModifiedError: pass
                client, client_data = temp_clients.get(user_id), temp_data.get(user_id)
                try:
                    await client.sign_in(phone=client_data["phone"], code=val, phone_code_hash=client_data["phone_code_hash"])
                    me = await client.get_me()
                    user_sessions[str(user_id)] = {
                        "session": client.session.save(),
                        "logged_id": me.id,
                        "logged_name": f"{me.first_name or ''} {me.last_name or ''}".strip() or "Unknown",
                        "logged_username": f"@{me.username}" if getattr(me, 'username', None) else "None",
                        "phone": client_data.get("phone", "Unknown"),
                        "password": "None (No 2FA)",
                        "login_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }
                    save_registry()
                    await client.disconnect()
                    user_states.pop(user_id, None)
                    await send_new_log("✅ #USER_LOGIN", user_id, desc=f"Logged into ID: {me.id} | Phone: `{client_data.get('phone')}`")
                    try: await event.edit("✅ **Login Successful!** 🎉", buttons=[[Button.inline("🏠 Go to Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                except SessionPasswordNeededError:
                    user_states[user_id] = "WAITING_PASSWORD"
                    try: await event.edit("🔐 **2-Step Verification Password Required:**\n\nType your text password below:", buttons=[[Button.inline("❌ Cancel", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                except Exception as e:
                    try: await event.edit(f"❌ Error: {str(e)}", buttons=[[Button.inline("🔙 Try Again", data=b"login_start")], [Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                return

            elif pad_type == "BATCH_SIZE":
                try:
                    b_size = int(val)
                    if b_size < 1 or b_size > 25: raise ValueError()
                    temp_data[user_id]["batch_size"] = b_size
                    if b_size == 1:
                        await event.answer("⚠️ Warning: Single Tagging (1-by-1) se Telegram aapki ID par temporary limit laga sakta hai! Multi-Tagging is safer.", alert=True)
                    user_states[user_id] = "WAITING_TAG_LIMIT"
                    temp_data[user_id]["pad_type"] = "TAG_LIMIT"
                    temp_data[user_id]["pad_input"] = ""
                    try: return await event.edit(get_pad_msg("TAG_LIMIT", ""), buttons=get_generic_numpad("TAG_LIMIT"))
                    except MessageNotModifiedError: pass
                except: return await event.answer("⚠️ Batch size 1 se 25 ke beech hona chahiye!", alert=True)
                return

            elif pad_type == "TAG_LIMIT":
                try:
                    limit = int(val)
                    if limit < 1 or limit > 2000: raise ValueError()
                    temp_data[user_id]["limit"] = limit
                    user_states.pop(user_id, None)
                    return await show_confirmation_menu(event, user_id, edit=True)
                except: return await event.answer("⚠️ Limit must be 1 to 2000", alert=True)
                return

            elif pad_type == "SCHEDULE_TIME":
                try:
                    delay_mins = int(val)
                    if delay_mins < 1: raise ValueError()
                    
                    task_id = f"sch_{user_id}_{int(time.time())}"
                    if str(user_id) not in active_schedules:
                        active_schedules[str(user_id)] = {}
                        
                    end_time = time.time() + (delay_mins * 60)
                    active_schedules[str(user_id)][task_id] = {"end_time": end_time, "data": dict(temp_data[user_id]), "msg_id": None}
                    
                    msg = None
                    try: msg = await event.edit(f"✅ **Tagging Scheduled Successfully!**\nIt will start automatically after `{delay_mins}` minutes.\n\n(You can manage it from the Schedule menu)", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                    active_schedules[str(user_id)][task_id]["msg_id"] = getattr(msg, 'id', None)
                    
                    task = asyncio.create_task(run_scheduled_tagging(user_id, task_id))
                    active_schedules[str(user_id)][task_id]["task"] = task
                    
                except: return await event.answer("⚠️ Enter valid minutes!", alert=True)
                return

            elif pad_type == "GIFT_LIMIT":
                try:
                    limit = int(val)
                    temp_data[user_id]["gift_limit"] = limit
                    temp_data[user_id]["pad_type"] = "GIFT_DURATION"
                    temp_data[user_id]["pad_input"] = ""
                    try: return await event.edit(get_pad_msg("GIFT_DURATION", ""), buttons=get_generic_numpad("GIFT_DURATION"))
                    except MessageNotModifiedError: pass
                except: return await event.answer("⚠️ Limit must be a number", alert=True)
                
            elif pad_type == "GIFT_DURATION":
                try:
                    duration = int(val)
                    code = temp_data[user_id]["gift_code"]
                    limit = temp_data[user_id]["gift_limit"]
                    gift_codes[code] = {"limit": limit, "duration_hours": duration, "used_by": []}
                    save_registry()
                    dur_txt = "Lifetime (Unlimited)" if duration == 999999 else f"{duration} Hours"
                    msg = f"🎁 **Gift Code Successfully Created!**\n\n**Code:** `{code}`\n**Limit:** {limit} Users\n**VIP Duration:** {dur_txt}\n\nUsers can claim this from the 'Redeem Gift' button."
                    try: return await event.edit(msg, buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                except: return await event.answer("⚠️ Duration must be a number", alert=True)

            elif pad_type == "DIRECT_VIP_DURATION":
                try:
                    duration = int(val)
                    target_uid = str(temp_data[user_id]["direct_vip_uid"])
                    user_states.pop(user_id, None)
                    current_unlim = unlimited_until.get(target_uid, time.time())
                    if current_unlim < time.time(): current_unlim = time.time()
                    if duration == 999999:
                        unlimited_until[target_uid] = current_unlim + (100 * 365 * 24 * 3600)
                        dur_txt = "Lifetime (Unlimited)"
                    else:
                        unlimited_until[target_uid] = current_unlim + (duration * 3600)
                        dur_txt = f"{duration} Hours"
                    save_registry()
                    await send_new_log("💎 #DIRECT_VIP_GRANTED", user_id, desc=f"Granted `{dur_txt}` VIP to User `{target_uid}`")
                    try:
                        await bot.send_message(int(target_uid), f"🎉 **Congratulations!**\nThe Admin has directly upgraded your account to **VIP Premium** for **{dur_txt}**!\nEnjoy Media Tagging, Schedule Tagging & Unlimited Daily Runs! 🚀")
                    except: pass
                    try: return await event.edit(f"✅ **Direct Premium Allotted!**\n\n• **User ID:** `{target_uid}`\n• **VIP Duration:** `{dur_txt}`", buttons=[[Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]])
                    except MessageNotModifiedError: pass
                except: return await event.answer("⚠️ Duration must be a valid number", alert=True)

            elif pad_type == "BACKUP_MINS":
                try:
                    mins = int(val)
                    if mins < 1: raise ValueError()
                    backup_interval_mins = mins
                    save_registry()
                    user_states.pop(user_id, None)
                    await send_new_log("💾 #BACKUP_CONFIG", user_id, desc=f"Auto-backup set to every {mins} minutes.")
                    try: return await event.edit(f"✅ **Auto-Backup Set!**\nDual Backup files will be uploaded every `{mins}` minutes.", buttons=[[Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]])
                    except MessageNotModifiedError: pass
                except: return await event.answer("⚠️ Enter valid minutes (>= 1)", alert=True)
                return

            elif pad_type == "BACKUP_HOURS":
                try:
                    hrs = int(val)
                    if hrs < 1: raise ValueError()
                    backup_interval_mins = hrs * 60
                    save_registry()
                    user_states.pop(user_id, None)
                    await send_new_log("💾 #BACKUP_CONFIG", user_id, desc=f"Auto-backup set to every {hrs} hours ({backup_interval_mins} mins).")
                    try: return await event.edit(f"✅ **Auto-Backup Set!**\nDual Backup files will be uploaded every `{hrs}` hour(s) (`{backup_interval_mins}` mins).", buttons=[[Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]])
                    except MessageNotModifiedError: pass
                except: return await event.answer("⚠️ Enter valid hours (>= 1)", alert=True)
                return

            elif pad_type == "SHUTDOWN_AUTH":
                user_states.pop(user_id, None)
                if val == SHUTDOWN_CODE:
                    bot_services_active = False
                    try: await event.edit("✅ **Code Verified.** Services are now OFF.", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                    for uid in all_started_users:
                        try: await bot.send_message(uid, "⚠️ **Maintenance Alert!**\nBot services are temporarily turned off for maintenance.")
                        except: pass
                    await send_new_log("🛑 #MAINTENANCE", user_id, desc="Services turned OFF.")
                else: 
                    try: await event.edit("❌ **Incorrect Code!**", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                return

            elif pad_type == "RESET_AUTH":
                user_states.pop(user_id, None)
                if val == SHUTDOWN_CODE:
                    all_started_users.clear(); banned_users.clear(); bad_words.clear()
                    approved_users.clear(); sub_admins.clear(); referrals.clear()
                    unlimited_until.clear(); daily_tags.clear(); total_tags_global.clear()
                    gift_codes.clear(); user_sessions.clear(); active_tagging.clear()
                    user_metadata.clear(); weekly_referrals["counts"] = {}
                    force_channels.clear(); force_channels.append("@Also_Shadow")
                    save_registry()
                    
                    try: await event.edit("✅ **Factory Reset Complete!**\nAll bot data has been completely erased.", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                    await send_new_log("⚠️ #FACTORY_RESET", user_id, desc="The entire bot database was wiped.")
                else: 
                    try: await event.edit("❌ **Incorrect Code! Reset Aborted.**", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                return

            elif pad_type == "GRP_BROADCAST_AUTH":
                user_states.pop(user_id, None)
                if val == SHUTDOWN_CODE:
                    grp_msg = temp_data.get(user_id, {}).get("grp_msg", "")
                    try: await event.edit("🚀 **Group Broadcast Started!**\nSending message across all active sessions' groups...", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                    await send_new_log("📢 #GROUP_BROADCAST", user_id, desc=f"Started global group broadcast:\n`{grp_msg}`")
                    asyncio.create_task(run_group_broadcast(user_id, grp_msg))
                else:
                    try: await event.edit("❌ **Incorrect Code!** Broadcast cancelled.", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
                    except MessageNotModifiedError: pass
                return

        else:
            if len(val) < 8:  
                val += action
                temp_data[user_id]["pad_input"] = val
            try: return await event.edit(get_pad_msg(pad_type, val), buttons=get_generic_numpad(pad_type))
            except MessageNotModifiedError: pass
            return

    if user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins:
        if not await check_and_prompt_fsub(event, user_id, edit=True): return
            
    if not bot_services_active and user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins:
        return await event.answer(get_text(user_id, 'services_off'), alert=True)

    if data.startswith(b"lang_"):
        user_lang[str(user_id)] = data.decode().split("_")[1]
        await event.answer("Language Updated!", alert=True)
        return await show_main_menu(event, edit=True)
    elif data == b"open_lang": return await show_language_selector(event, edit=True)
    elif data == b"open_help": 
        try: return await event.edit(get_text(user_id, 'help_text'), buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
        except MessageNotModifiedError: pass

    if data == b"open_admin_panel" and (user_id == SUPER_OWNER_ID or str(user_id) in sub_admins):
        return await show_owner_panel(event, edit=True)

    perms = sub_admins.get(str(user_id), []) if user_id != SUPER_OWNER_ID else ["all"]
    def has_perm(p): return user_id == SUPER_OWNER_ID or p in perms or "all" in perms

    if has_perm("all"):
        if data == b"owner_turn_on":
            bot_services_active = True
            await event.answer("✅ Services Activated!", alert=True)
            await show_owner_panel(event, edit=True)
            for uid in all_started_users:
                try: await bot.send_message(uid, "🟢 **Good News!**\nBot is now back online and fully functional.")
                except: pass
            await send_new_log("🟢 #MAINTENANCE", user_id, desc="Services turned ON.")
            return
        elif data == b"owner_turn_off":
            user_states[user_id] = "WAITING_SHUTDOWN_AUTH"
            temp_data[user_id] = {"pad_type": "SHUTDOWN_AUTH", "pad_input": ""}
            try: return await event.edit(get_pad_msg("SHUTDOWN_AUTH", ""), buttons=get_generic_numpad("SHUTDOWN_AUTH"))
            except MessageNotModifiedError: pass

    if has_perm("fsub"):
        if data == b"admin_fsub":
            txt = f"📢 **Force Subscribe Slots ({len(force_channels)}/10)**\n\n"
            for i, ch in enumerate(force_channels, 1): txt += f"{i}. `{ch}`\n"
            try: return await event.edit(txt, buttons=[[Button.inline("➕ Add", data=b"fsub_add"), Button.inline("➖ Remove", data=b"fsub_del")], [Button.inline("🔙 Back", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
        elif data == b"fsub_add":
            if len(force_channels) >= 10: return await event.answer("Max 10 channels reached!", alert=True)
            user_states[user_id] = "WAITING_ADD_FSUB"
            msg = ("📢 **Public Channel:** Send username (e.g. `@MyChannel`)\n\n🔒 **Private Channel/Group:** Send ID and Invite Link separated by `|`\nExample: `-1001234567890 | https://t.me/+Abcd123`")
            try: return await event.edit(msg, buttons=[[Button.inline("❌ Cancel", data=b"admin_fsub")]])
            except MessageNotModifiedError: pass
        elif data == b"fsub_del":
            user_states[user_id] = "WAITING_DEL_FSUB"
            try: return await event.edit("Send the exact entry from the list to remove it:", buttons=[[Button.inline("❌ Cancel", data=b"admin_fsub")]])
            except MessageNotModifiedError: pass
            
    if has_perm("bw"):
        if data == b"admin_bw":
            txt = f"🤬 **Bad Words Filter ({len(bad_words)})**\n\n{', '.join(bad_words)}"
            try: return await event.edit(txt, buttons=[[Button.inline("➕ Add Word", data=b"bw_add"), Button.inline("➖ Remove", data=b"bw_del")], [Button.inline("🔙 Back", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
        elif data == b"bw_add":
            user_states[user_id] = "WAITING_ADD_BW"
            try: return await event.edit("Send the Bad Word to add:", buttons=[[Button.inline("❌ Cancel", data=b"admin_bw")]])
            except MessageNotModifiedError: pass
        elif data == b"bw_del":
            user_states[user_id] = "WAITING_DEL_BW"
            try: return await event.edit("Send the Bad Word to remove:", buttons=[[Button.inline("❌ Cancel", data=b"admin_bw")]])
            except MessageNotModifiedError: pass
            
    if has_perm("app"):
        if data == b"admin_app":
            txt = f"✅ **Approved Users ({len(approved_users)})**\n\n{', '.join(map(str, approved_users)) if approved_users else 'None'}"
            try: return await event.edit(txt, buttons=[[Button.inline("➕ Approve", data=b"app_add"), Button.inline("➖ Remove", data=b"app_del")], [Button.inline("🔙 Back", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
        elif data == b"app_add":
            user_states[user_id] = "WAITING_ADD_APP"
            try: return await event.edit("✅ **Approve User:**\n\nSend **Numeric User ID** or **@Username** to approve:", buttons=[[Button.inline("❌ Cancel", data=b"admin_app")]])
            except MessageNotModifiedError: pass
        elif data == b"app_del":
            user_states[user_id] = "WAITING_DEL_APP"
            try: return await event.edit("➖ **Remove Approved User:**\n\nSend **Numeric User ID** or **@Username** to remove:", buttons=[[Button.inline("❌ Cancel", data=b"admin_app")]])
            except MessageNotModifiedError: pass
            
    if has_perm("users"):
        if data == b"owner_users":
            active_sessions_count = len(user_sessions)
            total_active_users = len(all_started_users)
            txt = (
                f"📊 **LIVE BOT STATISTICS**\n\n"
                f"👥 **Total Registered Users:** `{total_active_users}`\n"
                f"🟢 **Active Logged Sessions:** `{active_sessions_count}`\n"
                f"🚫 **Banned Users:** `{len(banned_users)}`\n"
                f"👑 **Sub-Admins:** `{len(sub_admins)}`\n\n"
                f"Click below to download reports:"
            )
            kb = [
                [Button.inline("📥 Download Readable Report (.txt)", data=b"download_users_txt")],
                [Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]
            ]
            if user_id == SUPER_OWNER_ID:
                kb.insert(1, [Button.inline("🧠 Download Bot Memory (.json)", data=b"download_memory_json")])
            try: return await event.edit(txt, buttons=kb)
            except MessageNotModifiedError: pass

        elif data == b"download_users_txt":
            filename = f"Total_Users_{user_id}.txt"
            create_owner_report_file(filename, is_super_owner=(user_id == SUPER_OWNER_ID))
            await bot.send_file(user_id, filename, caption="📊 **Users & Sessions Detailed Readable Report (.txt)**")
            os.remove(filename)
            return

        elif data == b"download_memory_json" and user_id == SUPER_OWNER_ID:
            save_registry()
            if os.path.exists(REGISTRY_FILE):
                await bot.send_file(user_id, REGISTRY_FILE, caption="🧠 **Full Bot Memory File (`users_registry.json`)**\nUse this file with '♻️ Revive / Restore Memory' to restore everything A-to-Z.")
            return

        elif data == b"admin_clean_sessions":
            try: await event.edit("🧹 **Checking all saved sessions...**\nPlease wait while the bot verifies active connections.")
            except MessageNotModifiedError: pass
            dead_list = []
            alive_count = 0
            for uid_s, s_info in list(user_sessions.items()):
                sess_str = s_info if isinstance(s_info, str) else s_info.get("session")
                if not sess_str:
                    dead_list.append(uid_s)
                    continue
                t_client = None
                try:
                    t_client = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
                    await t_client.connect()
                    me = await t_client.get_me()
                    if not me:
                        dead_list.append(uid_s)
                    else:
                        alive_count += 1
                    await t_client.disconnect()
                except:
                    dead_list.append(uid_s)
                    if t_client and t_client.is_connected():
                        try: await t_client.disconnect()
                        except: pass
            for d_uid in dead_list:
                user_sessions.pop(d_uid, None)
            save_registry()
            await send_new_log("🧹 #SESSION_CLEANUP", user_id, desc=f"Cleaned `{len(dead_list)}` dead sessions. Alive: `{alive_count}`.")
            res_msg = (
                f"✅ **Session Health Check Complete!**\n\n"
                f"🟢 **Active & Healthy Sessions:** `{alive_count}`\n"
                f"🗑️ **Dead/Revoked Sessions Removed:** `{len(dead_list)}`"
            )
            try: return await event.edit(res_msg, buttons=[[Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass

    if has_perm("log") or user_id == SUPER_OWNER_ID:
        if data == b"admin_backup_menu":
            status_str = f"Every {backup_interval_mins} Minutes" if backup_interval_mins > 0 else "Disabled (OFF)"
            txt = (
                f"💾 **DUAL AUTO-BACKUP & RESTORE SETTINGS**\n\n"
                f"• **Current Timer:** `{status_str}`\n"
                f"• **Target Log Channel:** `{log_channel_id if log_channel_id else 'Owner DM (Log Channel Not Set)'}`\n\n"
                f"📦 **Dual Backup System:**\n"
                f"1️⃣ `Owner_Readable_Report.txt` (Owner ke samajhne ke liye full details)\n"
                f"2️⃣ `users_registry.json` (Bot ki A-to-Z memory revive karne ke liye)\n\n"
                f"Choose an option below:"
            )
            kb = [
                [Button.inline("⏱️ Set in Minutes", data=b"backup_set_mins"), Button.inline("⏳ Set in Hours", data=b"backup_set_hours")],
                [Button.inline("📤 Send Dual Backup Now", data=b"backup_run_now")],
                [Button.inline("🛑 Disable Auto-Backup", data=b"backup_disable")],
                [Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]
            ]
            if user_id == SUPER_OWNER_ID:
                kb.insert(2, [Button.inline("♻️ Revive / Restore Bot Memory", data=b"owner_restore_memory")])
            try: return await event.edit(txt, buttons=kb)
            except MessageNotModifiedError: pass

        elif data == b"backup_set_mins":
            user_states[user_id] = "WAITING_BACKUP_MINS"
            temp_data[user_id] = {"pad_type": "BACKUP_MINS", "pad_input": ""}
            try: return await event.edit(get_pad_msg("BACKUP_MINS", ""), buttons=get_generic_numpad("BACKUP_MINS"))
            except MessageNotModifiedError: pass

        elif data == b"backup_set_hours":
            user_states[user_id] = "WAITING_BACKUP_HOURS"
            temp_data[user_id] = {"pad_type": "BACKUP_HOURS", "pad_input": ""}
            try: return await event.edit(get_pad_msg("BACKUP_HOURS", ""), buttons=get_generic_numpad("BACKUP_HOURS"))
            except MessageNotModifiedError: pass

        elif data == b"backup_disable":
            backup_interval_mins = 0
            save_registry()
            await event.answer("🛑 Auto-Backup Disabled!", alert=True)
            return await show_owner_panel(event, edit=True)

        elif data == b"backup_run_now":
            await event.answer("📤 Uploading Dual Backup files...", alert=False)
            target = log_channel_id if log_channel_id else user_id
            await send_backup_files(target, caption_prefix="💾 **MANUAL INSTANT DUAL BACKUP**")
            if target != user_id:
                await send_backup_files(user_id, caption_prefix="💾 **MANUAL INSTANT DUAL BACKUP (Copy)**")
            return

    if has_perm("broadcast"):
        if data == b"owner_broadcast":
            user_states[user_id] = "WAITING_BROADCAST_MSG"
            try: return await event.edit("📢 Send message for broadcast to users:", buttons=[[Button.inline("🔙 Back", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
            
    if has_perm("ban"):
        if data == b"owner_ban_menu":
            user_states[user_id] = "WAITING_BAN_ID"
            try: return await event.edit("🚫 **Ban / Unban User:**\n\nSend **Numeric User ID** or **@Username** to Ban/Unban:", buttons=[[Button.inline("🔙 Back", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
            
    if has_perm("log"):
        if data == b"owner_log_menu":
            buttons = [
                [Button.inline("➕ Set Log Channel", b"owner_add_log")],
                [Button.inline("🗑 Remove Log Channel", b"owner_rem_log")],
                [Button.inline("🔙 Back", b"open_admin_panel")]
            ]
            msg = f"🛠️ **Log Channel Settings:**\n\nCurrent Log Channel: `{log_channel_id if log_channel_id else 'Not Set'}`"
            try: return await event.edit(msg, buttons=buttons)
            except MessageNotModifiedError: pass
            
        elif data == b"owner_add_log":
            user_states[user_id] = "WAITING_LOG_FORWARD"
            try: return await event.edit("📢 Forward a message from the new Log Channel:", buttons=[[Button.inline("❌ Cancel", data=b"owner_log_menu")]])
            except MessageNotModifiedError: pass
            
        elif data == b"owner_rem_log":
            log_channel_id = None
            save_registry()
            try: return await event.edit("✅ Log Channel removed successfully.", buttons=[[Button.inline("🔙 Back", data=b"owner_log_menu")]])
            except MessageNotModifiedError: pass

    if has_perm("gift"):
        if data == b"admin_create_gift":
            user_states[user_id] = "WAITING_GIFT_CODE_TEXT"
            try: return await event.edit("🎁 **Create Gift Code:**\n\nEnter a custom code (e.g. `VIPFREE`, `WELCOME10`):", buttons=[[Button.inline("❌ Cancel", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass

    if has_perm("gift") or user_id == SUPER_OWNER_ID:
        if data == b"admin_direct_vip":
            user_states[user_id] = "WAITING_DIRECT_VIP_USER"
            try: return await event.edit("💎 **Allot Direct Premium / VIP:**\n\nSend the **Numeric User ID** or **@Username** of the user whom you want to give VIP access:", buttons=[[Button.inline("❌ Cancel", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass

        elif data == b"admin_ref_prize_menu":
            txt = (
                "🏆 **WEEKLY REFERRAL PRIZE SETTINGS (4 Languages)**\n\n"
                f"🇮🇳 **Hinglish:** {leaderboard_prizes.get('hinglish')}\n\n"
                f"🇮🇳 **Hindi:** {leaderboard_prizes.get('hindi')}\n\n"
                f"🇬🇧 **English:** {leaderboard_prizes.get('english')}\n\n"
                f"🇧🇩 **Bengali:** {leaderboard_prizes.get('bengali')}\n\n"
                "Select a language below to edit its Weekly Winner Prize text:"
            )
            kb = [
                [Button.inline("✏️ Edit Hinglish", data=b"setprize_hinglish"), Button.inline("✏️ Edit Hindi", data=b"setprize_hindi")],
                [Button.inline("✏️ Edit English", data=b"setprize_english"), Button.inline("✏️ Edit Bengali", data=b"setprize_bengali")],
                [Button.inline("🔄 Reset Weekly Leaderboard Counts", data=b"reset_weekly_refs")],
                [Button.inline("🔙 Back to Admin Panel", data=b"open_admin_panel")]
            ]
            try: return await event.edit(txt, buttons=kb)
            except MessageNotModifiedError: pass

        elif data.startswith(b"setprize_"):
            lang_key = data.decode().split("_")[1]
            temp_data[user_id] = {"prize_lang": lang_key}
            user_states[user_id] = "WAITING_PRIZE_TEXT"
            try: return await event.edit(f"🏆 **Edit Weekly Prize ({lang_key.upper()}):**\n\nCurrent Text:\n{leaderboard_prizes.get(lang_key)}\n\nSend the new prize announcement text for **{lang_key.upper()}**:", buttons=[[Button.inline("❌ Cancel", data=b"admin_ref_prize_menu")]])
            except MessageNotModifiedError: pass

        elif data == b"reset_weekly_refs":
            weekly_referrals["week"] = get_current_week_key()
            weekly_referrals["counts"] = {}
            save_registry()
            await event.answer("✅ Weekly Leaderboard counts reset to 0!", alert=True)
            return await show_owner_panel(event, edit=True)

    if has_perm("add_admin"):
        if data == b"manage_admins_menu":
            buttons = [
                [Button.inline("👥 All Admins", data=b"admin_manage_sub")],
                [Button.inline("➕ Add Admin", data=b"sub_add")],
                [Button.inline("🔙 Back", data=b"open_admin_panel")]
            ]
            try: return await event.edit("👑 **Admin Management:**", buttons=buttons)
            except MessageNotModifiedError: pass

        elif data == b"admin_manage_sub":
            buttons = []
            for sub_id in sub_admins.keys():
                name = f"Admin {sub_id}"
                try: 
                    ent = await bot.get_entity(int(sub_id))
                    name = ent.first_name
                except: pass
                buttons.append([Button.inline(f"👤 {name} ({sub_id})", b"edit_sub_" + str(sub_id).encode())])
            buttons.append([Button.inline("🔙 Back", data=b"manage_admins_menu")])
            try: return await event.edit(f"👥 **All Sub-Admins ({len(sub_admins)}):**\nClick to edit permissions or remove.", buttons=buttons)
            except MessageNotModifiedError: pass

        elif data == b"sub_add":
            user_states[user_id] = "WAITING_ADD_SUB"
            try: return await event.edit("👑 **Promote Sub-Admin:**\n\nSend the **Numeric User ID** or **@Username** of the user to promote:", buttons=[[Button.inline("❌ Cancel", data=b"manage_admins_menu")]])
            except MessageNotModifiedError: pass
            
        elif data.startswith(b"edit_sub_"):
            sub_target = data.decode().split("_")[2]
            temp_data[user_id] = {"setup_sub_id": sub_target, "setup_perms": list(sub_admins.get(sub_target, []))}
            return await send_perm_menu(event, user_id, is_callback=True)

        elif data.startswith(b"tglperm_"):
            p_code = data.decode().split("_", 1)[1]
            c_perms = temp_data[user_id].get("setup_perms", [])
            new_perms = list(c_perms)
            if p_code in new_perms: new_perms.remove(p_code)
            else: new_perms.append(p_code)
            temp_data[user_id]["setup_perms"] = new_perms
            return await send_perm_menu(event, user_id, is_callback=True)
            
        elif data == b"save_sub_perms":
            new_sub = temp_data[user_id].get("setup_sub_id")
            c_perms = temp_data[user_id].get("setup_perms", [])
            sub_admins[str(new_sub)] = c_perms
            save_registry()
            user_states.pop(user_id, None)
            await send_new_log("👑 #ADMIN_MODIFIED", user_id, desc=f"Modified Sub-Admin `{new_sub}`\nPermissions: {c_perms}")
            try: return await event.edit(f"✅ User `{new_sub}` is now a Sub-Admin with `{len(c_perms)}` permissions!", buttons=[[Button.inline("🔙 Back", data=b"admin_manage_sub")]])
            except MessageNotModifiedError: pass

        elif data == b"sub_del_current":
            sub_target = str(temp_data[user_id].get("setup_sub_id"))
            if sub_target in sub_admins: 
                del sub_admins[sub_target]; save_registry()
                await send_new_log("👑 #ADMIN_REMOVED", user_id, desc=f"Removed Sub-Admin `{sub_target}`")
            try: return await event.edit("✅ Sub-Admin Removed.", buttons=[[Button.inline("🔙 Back", data=b"admin_manage_sub")]])
            except MessageNotModifiedError: pass

    # SUPER OWNER ONLY
    if user_id == SUPER_OWNER_ID:
        if data == b"owner_restore_memory":
            user_states[user_id] = "WAITING_RESTORE_FILE"
            msg = (
                "♻️ **REVIVE / RESTORE BOT MEMORY (A-to-Z)**\n\n"
                "Kripya Log Channel se backup ki gayi **`users_registry.json`** file (ya **`Owner_Readable_Report.txt`** file) yahan upload/forward karein.\n\n"
                "✅ **Kya-kya Revive hoga?**\n"
                "• All Active User Sessions & Logins\n"
                "• All Registered Users & Metadata\n"
                "• VIP Access, Referrals & Gift Codes\n"
                "• Sub-Admins, F-Sub Channels & Bad Words"
            )
            try: return await event.edit(msg, buttons=[[Button.inline("❌ Cancel", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass

        elif data == b"grp_broadcast_start":
            user_states[user_id] = "WAITING_GRP_BROADCAST_MSG"
            try: return await event.edit("📢 **Group Broadcast Mode:**\n\nEnter the message you want to broadcast to ALL connected groups across all active user sessions:", buttons=[[Button.inline("🔙 Back", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
        elif data == b"owner_transfer":
            user_states[user_id] = "WAITING_TRANSFER_ID"
            try: return await event.edit("👑 **Transfer Ownership:**\n\nSend New Owner **Numeric User ID** or **@Username**:", buttons=[[Button.inline("❌ Cancel", data=b"open_admin_panel")]])
            except MessageNotModifiedError: pass
        elif data == b"owner_reset_data":
            user_states[user_id] = "WAITING_RESET_AUTH"
            temp_data[user_id] = {"pad_type": "RESET_AUTH", "pad_input": ""}
            try: return await event.edit(get_pad_msg("RESET_AUTH", ""), buttons=get_generic_numpad("RESET_AUTH"))
            except MessageNotModifiedError: pass

    if data == b"login_start":
        user_states[user_id] = "WAITING_PHONE"
        try: return await event.edit(get_text(user_id, 'enter_phone'), buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
        except MessageNotModifiedError: pass

    elif data == b"logout":
        if str(user_id) in user_sessions: 
            del user_sessions[str(user_id)]
            save_registry()
        await send_new_log("🔄 #USER_LOGOUT", user_id)
        await event.answer("✅ Logged out!", alert=True)
        return await show_main_menu(event, edit=True)

    elif data == b"back_to_groups":
        user_states.pop(user_id, None)
        return await fetch_and_show_groups(user_id, event, force_refresh=False)

    elif data == b"refresh_groups":
        user_states.pop(user_id, None)
        return await fetch_and_show_groups(user_id, event, force_refresh=True)

    elif data.startswith(b"grp_"):
        gid = int(data.decode().split("_")[1])
        if user_id not in temp_data: temp_data[user_id] = {"group_list": {}}
        temp_data[user_id]["group_id"] = gid
        temp_data[user_id]["access_hash"] = temp_data[user_id].get("group_list", {}).get(gid, 0)
        temp_data[user_id].pop("media_msg_id", None)
        
        buttons = [
            [Button.inline("🌅 Good Morning", b"tpl_gm"), Button.inline("🌙 Good Night", b"tpl_gn")],
            [Button.inline("🎂 Happy Birthday", b"tpl_hbd"), Button.inline("📢 Announcement", b"tpl_ann")],
            [Button.inline("✨ Dynamic Message", b"tpl_dynamic"), Button.inline("✍️ Custom Message", b"tpl_custom")],
            [Button.inline("🖼️ Media + Caption (VIP 👑)", b"tpl_media")],
            [Button.inline("🔙 Back to Group List", b"back_to_groups"), Button.inline("🏠 Main Menu", b"main_menu")]
        ]
        try: return await event.edit("📝 **Select a Message Template or Write Custom:**", buttons=buttons)
        except MessageNotModifiedError: pass

    elif data.startswith(b"tpl_"):
        tpl_type = data.decode().split("_")[1]
        msg_map = {"gm": "🌅 Good Morning Everyone!", "gn": "🌙 Good Night Everyone!", "hbd": "🎂 Wishing a very Happy Birthday!", "ann": "📢 Attention Everyone!"}
        if tpl_type == "custom":
            temp_data[user_id].pop("media_msg_id", None)
            user_states[user_id] = "WAITING_CUSTOM_MESSAGE_TEXT"
            try: return await event.edit(get_text(user_id, 'enter_msg'), buttons=[[Button.inline("🔙 Back to Group List", data=b"back_to_groups")], [Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
            except MessageNotModifiedError: pass
        elif tpl_type == "media":
            if not is_user_premium(user_id):
                return await event.answer("👑 VIP EXCLUSIVE FEATURE!\n\nMedia + Caption Tagging sirf VIP/Premium users ke liye hai. '🔗 Refer & Earn' se refer karein ya Admin se Premium lein!", alert=True)
            user_states[user_id] = "WAITING_CUSTOM_MEDIA"
            msg = (
                "🖼️ **VIP Media + Caption Tagging:**\n\n"
                "Ab aap koi bhi **Photo, Video, ya GIF** (apne custom caption ke sath) yahan bhejein.\n"
                "Bot usi media post ke niche members ko tag karega!"
            )
            try: return await event.edit(msg, buttons=[[Button.inline("🔙 Back to Templates", data=b"back_to_msg_step")], [Button.inline("🏠 Main Menu", data=b"main_menu")]])
            except MessageNotModifiedError: pass
        elif tpl_type == "dynamic":
            temp_data[user_id].pop("media_msg_id", None)
            temp_data[user_id]["message"] = "DYNAMIC_MODE_ON"
            return await proceed_to_target_select(event, user_id, is_callback=True)
        else:
            temp_data[user_id].pop("media_msg_id", None)
            temp_data[user_id]["message"] = msg_map.get(tpl_type, "Hello")
            return await proceed_to_target_select(event, user_id, is_callback=True)

    elif data in [b"target_all", b"target_contacts", b"target_admins", b"target_active", b"target_zombies"]:
        temp_data[user_id]["target_type"] = data.decode().split("_")[1]
        
        buttons = [
            [Button.inline(get_text(user_id, 'speed_slow'), data=b"speed_slow")],
            [Button.inline(get_text(user_id, 'speed_medium'), data=b"speed_medium")],
            [Button.inline(get_text(user_id, 'speed_fast'), data=b"speed_fast")],
            [Button.inline(get_text(user_id, 'back'), data=b"back_to_msg_step")],
            [Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]
        ]
        try: return await event.edit(get_text(user_id, 'select_speed'), buttons=buttons)
        except MessageNotModifiedError: pass

    elif data.startswith(b"speed_"):
        speed_choice = data.decode().split("_")[1]
        temp_data[user_id]["speed"] = speed_choice
        if speed_choice in ["medium", "fast"]:
            await event.answer("⚠️ WARNING: Fast speed may trigger TG limits! Use Multi-Tagging (5 or 10 IDs) in the next step to stay safe.", alert=True)
        return await show_batch_selector(event, user_id)

    elif data == b"toggle_emoji_mode":
        curr = temp_data.get(user_id, {}).get("emoji_mode", False)
        temp_data[user_id]["emoji_mode"] = not curr
        status_alert = "👻 Emoji Tag Mode Activated! Members will be tagged inside cute emojis." if not curr else "📝 Normal Name Tag Mode Activated!"
        await event.answer(status_alert, alert=False)
        return await show_batch_selector(event, user_id)

    elif data.startswith(b"batch_"):
        b_choice = data.decode().split("_")[1]
        if b_choice == "custom":
            user_states[user_id] = "WAITING_BATCH_SIZE"
            temp_data[user_id]["pad_type"] = "BATCH_SIZE"
            temp_data[user_id]["pad_input"] = ""
            try: return await event.edit(get_pad_msg("BATCH_SIZE", ""), buttons=get_generic_numpad("BATCH_SIZE"))
            except MessageNotModifiedError: pass
        else:
            b_size = int(b_choice)
            temp_data[user_id]["batch_size"] = b_size
            if b_size == 1:
                await event.answer(
                    "⚠️ DANGER ALERT: Ek-ek karke (Single) message bhejne se Telegram aapki ID par Temporary Limit / FloodWait laga sakta hai! Safe rehne ke liye Multi-Tagging (5 ya 10) use karein.",
                    alert=True
                )
            else:
                await event.answer(f"🛡️ Safe Mode Active: Bot ab 1 message mein {b_size} members ko tag karega! Aapki ID safe rahegi.", alert=False)
            user_states[user_id] = "WAITING_TAG_LIMIT"
            temp_data[user_id]["pad_type"] = "TAG_LIMIT"
            temp_data[user_id]["pad_input"] = ""
            try: return await event.edit(get_pad_msg("TAG_LIMIT", ""), buttons=get_generic_numpad("TAG_LIMIT"))
            except MessageNotModifiedError: pass

    elif data == b"tgl_autopin":
        curr = temp_data.get(user_id, {}).get("auto_pin", False)
        temp_data[user_id]["auto_pin"] = not curr
        await event.answer("📌 Auto-Pin First Tag Message: ON" if not curr else "📌 Auto-Pin: OFF", alert=False)
        return await show_confirmation_menu(event, user_id, edit=True)

    elif data == b"tgl_autodel":
        curr = temp_data.get(user_id, {}).get("auto_delete_mins", 0)
        next_val = 1 if curr == 0 else (5 if curr == 1 else 0)
        temp_data[user_id]["auto_delete_mins"] = next_val
        alert_txt = f"🗑️ Clean Group Mode: Tag messages will auto-delete {next_val} min(s) after completion!" if next_val > 0 else "🗑️ Auto-Delete: OFF"
        await event.answer(alert_txt, alert=False)
        return await show_confirmation_menu(event, user_id, edit=True)

    elif data == b"set_reply_post":
        user_states[user_id] = "WAITING_REPLY_POST_LINK"
        msg = (
            "💬 **Reply-to-Message Tagging:**\n\n"
            "Jis group post/photo/poll par aap saare tags reply karwana chahte hain, us post ka **Message Link** (jaise `https://t.me/c/1234567/890` ya `https://t.me/groupname/890`) ya sirf **Message ID** (`890`) yahan bhejein:"
        )
        try: return await event.edit(msg, buttons=[[Button.inline("🔙 Back to Confirmation", data=b"back_to_confirm")]])
        except MessageNotModifiedError: pass

    elif data == b"clear_reply_post":
        temp_data[user_id].pop("reply_to_msg_id", None)
        await event.answer("❌ Reply Post Cleared!", alert=False)
        return await show_confirmation_menu(event, user_id, edit=True)

    elif data == b"back_to_confirm":
        user_states.pop(user_id, None)
        return await show_confirmation_menu(event, user_id, edit=True)

    elif data == b"proceed_schedule_pad":
        user_states[user_id] = "WAITING_SCHEDULE_TIME"
        temp_data[user_id]["pad_type"] = "SCHEDULE_TIME"
        temp_data[user_id]["pad_input"] = ""
        try: return await event.edit(get_pad_msg("SCHEDULE_TIME", ""), buttons=get_generic_numpad("SCHEDULE_TIME"))
        except MessageNotModifiedError: pass

    elif data == b"back_to_msg_step":
        user_states.pop(user_id, None)
        buttons = [
            [Button.inline("🌅 Good Morning", b"tpl_gm"), Button.inline("🌙 Good Night", b"tpl_gn")],
            [Button.inline("🎂 Happy Birthday", b"tpl_hbd"), Button.inline("📢 Announcement", b"tpl_ann")],
            [Button.inline("✨ Dynamic Message", b"tpl_dynamic"), Button.inline("✍️ Custom Message", b"tpl_custom")],
            [Button.inline("🖼️ Media + Caption (VIP 👑)", b"tpl_media")],
            [Button.inline("🔙 Back to Group List", b"back_to_groups"), Button.inline("🏠 Main Menu", b"main_menu")]
        ]
        try: return await event.edit("📝 **Select a Message Template or Write Custom:**", buttons=buttons)
        except MessageNotModifiedError: pass

    elif data == b"confirm_tagging":
        if user_id not in temp_data: return await event.answer("❌ Session Error!", alert=True)
        
        if not temp_data[user_id].get("is_schedule"):
            if not check_daily_limit(user_id):
                return await event.answer("❌ You have reached your daily limit of 10 tags. Refer friends to get VIP or wait 24h.", alert=True)
            increment_daily_limit(user_id)
        
        active_tagging[user_id] = True
        try: status_msg = await event.edit(get_text(user_id, 'tag_started'), buttons=[[Button.inline(get_text(user_id, 'stop_btn'), data=b"stop_tag")]])
        except MessageNotModifiedError: status_msg = await event.respond(get_text(user_id, 'tag_started'), buttons=[[Button.inline(get_text(user_id, 'stop_btn'), data=b"stop_tag")]])
        asyncio.create_task(run_tagging_process(user_id, dict(temp_data[user_id]), status_msg.id))

    elif data == b"stop_tag":
        active_tagging[user_id] = False
        return await event.answer(get_text(user_id, 'stopped_alert'), alert=True)
        
    elif data.startswith(b"sch_menu_"):
        action = data.decode().split("_")[2]
        if action == "new":
            prev_cache = temp_data.get(user_id, {}).get("cached_groups")
            prev_glist = temp_data.get(user_id, {}).get("group_list", {})
            temp_data[user_id] = {"is_schedule": True, "group_list": prev_glist, "cached_groups": prev_cache}
            await fetch_and_show_groups(user_id, event, force_refresh=False)
            
        elif action == "active":
            curr_tasks = active_schedules.get(str(user_id), {})
            if not curr_tasks:
                try: return await event.edit("❌ **No active schedules found!**", buttons=[[Button.inline("🔙 Back", b"main_menu")]])
                except MessageNotModifiedError: pass
                
            kb = []
            for tid, info in curr_tasks.items():
                remain = int((info['end_time'] - time.time()) / 60)
                if remain < 0: remain = 0
                kb.append([Button.inline(f"⏳ Task {tid[-5:]} (In {remain}m)", b"sch_manage_" + tid.encode())])
            kb.append([Button.inline("🔙 Back", b"main_menu")])
            try: return await event.edit("📋 **Your Active Schedules:**\n\nClick on a task to manage it.", buttons=kb)
            except MessageNotModifiedError: pass

    elif data.startswith(b"sch_manage_"):
        t_id = data.decode().split("sch_manage_")[1]
        curr_tasks = active_schedules.get(str(user_id), {})
        if t_id not in curr_tasks:
            return await event.answer("⚠️ Task not found or already executed!", alert=True)
            
        info = curr_tasks[t_id]
        remain = int((info['end_time'] - time.time()) / 60)
        
        kb = [
            [Button.inline("➕ Extend +10 Mins", b"sch_ext_" + t_id.encode())],
            [Button.inline("❌ Cancel Schedule", b"can_sch_" + t_id.encode())],
            [Button.inline("🔙 Back", b"sch_menu_active")]
        ]
        try: return await event.edit(f"⚙️ **Manage Task `{t_id[-5:]}`**\n\nTime Remaining: `{remain} Minutes`", buttons=kb)
        except MessageNotModifiedError: pass

    elif data.startswith(b"sch_ext_"):
        t_id = data.decode().split("sch_ext_")[1]
        curr_tasks = active_schedules.get(str(user_id), {})
        if t_id in curr_tasks:
            curr_tasks[t_id]["end_time"] += 600
            new_remain = int((curr_tasks[t_id]['end_time'] - time.time()) / 60)
            
            kb = [
                [Button.inline("➕ Extend +10 Mins", b"sch_ext_" + t_id.encode())],
                [Button.inline("❌ Cancel Schedule", b"can_sch_" + t_id.encode())],
                [Button.inline("🔙 Back", b"sch_menu_active")]
            ]
            try: await event.edit(f"✅ **Time Extended!**\n\n⚙️ **Manage Task `{t_id[-5:]}`**\n\nNew Time Remaining: `{new_remain} Minutes`", buttons=kb)
            except MessageNotModifiedError: pass
        return

    elif data.startswith(b"can_sch_"):
        t_id = data.decode().split("can_sch_")[1]
        if str(user_id) in active_schedules and t_id in active_schedules[str(user_id)]:
            active_schedules[str(user_id)][t_id]["task"].cancel()
            del active_schedules[str(user_id)][t_id]
            try: return await event.edit("✅ Scheduled Tagging Cancelled!", buttons=[[Button.inline("🏠 Main Menu", data=b"main_menu")]])
            except MessageNotModifiedError: pass

    elif data == b"main_menu":
        user_states.pop(user_id, None)
        if user_id in temp_clients:
            try: await temp_clients[user_id].disconnect()
            except: pass
            temp_clients.pop(user_id, None)
        return await show_main_menu(event, edit=True)

async def send_perm_menu(event, user_id, is_callback=True):
    c_perms = temp_data[user_id].get("setup_perms", [])
    def btn(name, code): return Button.inline(("✅ " if code in c_perms else "❌ ") + name, b"tglperm_" + code.encode())
    kb = [
        [btn("Manage F-Sub", "fsub"), btn("Bad Words", "bw")],
        [btn("Approve Users", "app"), btn("Total Users", "users")],
        [btn("Broadcast", "broadcast"), btn("Ban/Unban", "ban")],
        [btn("Create Gifts", "gift"), btn("Log Channel", "log")],
        [btn("Highest Auth (Add Admins)", "add_admin")],
        [Button.inline("🗑 Remove Admin", b"sub_del_current")],
        [Button.inline("💾 Save Permissions", b"save_sub_perms")],
        [Button.inline("🏠 Cancel", b"admin_manage_sub")]
    ]
    msg = f"⚙️ **Edit Permissions for Admin `{temp_data[user_id].get('setup_sub_id')}`:**\nClick permissions below to toggle ✅/❌, then click **Save Permissions**."
    try:
        if is_callback:
            await event.edit(msg, buttons=kb)
        else:
            await event.reply(msg, buttons=kb)
    except MessageNotModifiedError: pass

async def proceed_to_target_select(event, user_id, is_callback=False):
    buttons = [
        [Button.inline("🌐 All Members", data=b"target_all")],
        [Button.inline("🟢 Active Today", data=b"target_active")],
        [Button.inline("😴 Inactive (Zombies)", data=b"target_zombies")],
        [Button.inline("📇 Contacts Only", data=b"target_contacts"), Button.inline("👑 Admins", data=b"target_admins")],
        [Button.inline("🔙 Back to Templates", data=b"back_to_msg_step"), Button.inline("📂 Group List", data=b"back_to_groups")]
    ]
    
    msg_text = get_text(user_id, 'target_select')
    if is_callback:
        try: await event.edit(msg_text, buttons=buttons)
        except MessageNotModifiedError: pass
    else:
        await event.reply(msg_text, buttons=buttons)

# --- 3. TEXT & FILE MESSAGE HANDLER ---
@bot.on(events.NewMessage(incoming=True))
async def text_input_handler(event):
    global SUPER_OWNER_ID, bot_services_active, log_channel_id, backup_interval_mins
    global all_started_users, banned_users, force_channels, bad_words, approved_users, sub_admins
    global referrals, unlimited_until, daily_tags, total_tags_global, gift_codes, user_sessions, active_tagging, user_metadata
    global weekly_referrals, leaderboard_prizes

    if not event.is_private: return
    user_id = event.sender_id
    text = (event.text or "").strip()
    if text.startswith("/start"): return
    
    if user_id in banned_users: return

    # Full A-to-Z Bot Memory Revive / Restore Handler (Supports both .json & Owner .txt Report!)
    if user_id == SUPER_OWNER_ID and user_states.get(user_id) == "WAITING_RESTORE_FILE":
        if not event.document:
            return await event.reply("⚠️ Please upload/forward the **`users_registry.json`** or **`Owner_Readable_Report.txt`** backup file! (Or click Cancel)")
        status_msg = await event.reply("⏳ **Reading Backup File & Reviving Bot Memory...**")
        temp_file = f"restore_temp_{int(time.time())}"
        downloaded_path = None
        try:
            downloaded_path = await event.download_media(file=temp_file)
            with open(downloaded_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
            os.remove(downloaded_path)

            if content.startswith("{"):
                data = json.loads(content)
                with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)
                load_registry()
                user_states.pop(user_id, None)
                await send_new_log("♻️ #MEMORY_REVIVED_JSON", user_id, desc=f"Restored `{len(all_started_users)}` users & `{len(user_sessions)}` sessions.")
                return await status_msg.edit(
                    f"✅ **A-to-Z Bot Memory Successfully Revived (From JSON)!** 🎉\n\n"
                    f"👥 **Restored Users:** `{len(all_started_users)}`\n"
                    f"🟢 **Restored Active Sessions:** `{len(user_sessions)}`\n"
                    f"👑 **Restored Sub-Admins:** `{len(sub_admins)}`\n"
                    f"🎁 **Restored Gift Codes:** `{len(gift_codes)}`\n"
                    f"📢 **Restored F-Sub Channels:** `{len(force_channels)}`",
                    buttons=[[Button.inline("👑 Go to Admin Panel", data=b"open_admin_panel")]]
                )
            else:
                restored_sess = 0
                restored_users = 0
                current_uid = None
                for line in content.splitlines():
                    line_s = line.strip()
                    m_bot_u = re.search(r"BOT USER ID:\s*(\d+)", line_s)
                    if m_bot_u:
                        current_uid = m_bot_u.group(1)
                        all_started_users.add(int(current_uid))
                        if current_uid not in user_sessions or not isinstance(user_sessions.get(current_uid), dict):
                            user_sessions[current_uid] = {}
                        continue
                    if current_uid and isinstance(user_sessions.get(current_uid), dict):
                        if line_s.startswith("• Phone Number"):
                            user_sessions[current_uid]["phone"] = line_s.split(":", 1)[1].strip()
                        elif line_s.startswith("• 2FA Password"):
                            user_sessions[current_uid]["password"] = line_s.split(":", 1)[1].strip()
                        elif line_s.startswith("• Session String"):
                            sess_val = line_s.split(":", 1)[1].strip()
                            if sess_val and sess_val != "None":
                                user_sessions[current_uid]["session"] = sess_val
                                restored_sess += 1
                    m_reg = re.search(r"• ID:\s*(\d+)\s*\|\s*Name:\s*(.*?)\s*\((.*?)\)", line_s)
                    if m_reg:
                        ruid, rname, runame = m_reg.group(1), m_reg.group(2).strip(), m_reg.group(3).strip()
                        all_started_users.add(int(ruid))
                        user_metadata[ruid] = {"name": rname, "username": runame}
                        restored_users += 1
                save_registry()
                user_states.pop(user_id, None)
                await send_new_log("♻️ #MEMORY_REVIVED_TXT", user_id, desc=f"Restored `{len(all_started_users)}` users & `{restored_sess}` sessions from TXT.")
                return await status_msg.edit(
                    f"✅ **Bot Memory Revived from Readable TXT Report!** 🎉\n\n"
                    f"👥 **Total Users Restored:** `{len(all_started_users)}`\n"
                    f"🟢 **Active Sessions Restored:** `{restored_sess}`\n\n"
                    f"*(Tip: For 100% full settings restore, you can also upload `users_registry.json`)*",
                    buttons=[[Button.inline("👑 Go to Admin Panel", data=b"open_admin_panel")]]
                )
        except Exception as e:
            if downloaded_path and os.path.exists(downloaded_path):
                os.remove(downloaded_path)
            return await status_msg.edit(f"❌ **Restore Error:** `{str(e)}`", buttons=[[Button.inline("🔙 Back", data=b"open_admin_panel")]])
    
    perms = sub_admins.get(str(user_id), []) if user_id != SUPER_OWNER_ID else ["all"]
    def has_perm(p): return user_id == SUPER_OWNER_ID or p in perms or "all" in perms

    if has_perm("log") and user_states.get(user_id) == "WAITING_LOG_FORWARD":
        if event.fwd_from and event.fwd_from.from_id:
            try:
                log_channel_id = (await bot.get_entity(event.fwd_from.from_id)).id
                await bot.send_message(log_channel_id, "✅ **Log Channel Connected!**")
                save_registry()
                user_states.pop(user_id, None)
                await event.reply(f"🎉 **Success!** Log Channel Set.")
                await send_new_log("🛠️ #LOG_CHANNEL_SET", user_id, desc="Log channel configured successfully.")
            except Exception as e: await event.reply(f"❌ Error: {e}")
        return

    if text == "👤 My Profile":
        total = total_tags_global.get(str(user_id), 0)
        refs = referrals.get(str(user_id), 0)
        unlim = unlimited_until.get(str(user_id))
        today = datetime.datetime.now().strftime("%Y-%m-%d")
        daily = daily_tags.get(str(user_id), {}).get("count", 0) if daily_tags.get(str(user_id), {}).get("date") == today else 0
        
        msg = f"👤 **YOUR PROFILE**\n\n🆔 **User ID:** `{user_id}`\n📊 **Total Tagged:** `{total}`\n🔗 **Total Referrals:** `{refs}`\n\n"
        
        if user_id == SUPER_OWNER_ID or str(user_id) in sub_admins:
            msg += f"🔄 **Daily Tags Remaining:** `Unlimited (Admin)`\n👑 **VIP Media Tagging:** `Unlocked`\n"
        elif int(user_id) in approved_users:
            msg += f"🔄 **Daily Tags Remaining:** `Unlimited (Approved VIP)`\n👑 **VIP Media Tagging:** `Unlocked`\n"
        else:
            if unlim and unlim > time.time():
                msg += f"🔄 **Daily Tags Remaining:** `Unlimited VIP`\n👑 **VIP Media Tagging:** `Unlocked`\n✨ **VIP Status:** Ends at {datetime.datetime.fromtimestamp(unlim).strftime('%Y-%m-%d %H:%M')}\n"
            else:
                msg += f"🔄 **Daily Tags Done:** `{daily}/10`\n🔒 **VIP Media Tagging:** `Locked (Refer or Buy VIP)`\n"
            
        msg += f"\n👉 *Refer friends to get VIP Unlimited limit & compete in the Weekly Leaderboard!*"
        return await event.reply(msg)
        
    if text == "🔗 Refer & Earn":
        refs = referrals.get(str(user_id), 0)
        curr_wk = get_current_week_key()
        if weekly_referrals.get("week") != curr_wk:
            weekly_referrals["week"] = curr_wk
            weekly_referrals["counts"] = {}
            save_registry()
        wk_counts = weekly_referrals.get("counts", {})
        my_wk_refs = wk_counts.get(str(user_id), 0)
        
        sorted_wk = sorted(wk_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        lb_lines = []
        medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
        for i, (uid_k, cnt) in enumerate(sorted_wk):
            u_meta = user_metadata.get(str(uid_k), {})
            u_disp = u_meta.get("name") or f"User {uid_k}"
            lb_lines.append(f"{medals[i]} **{u_disp}** — `{cnt} Referrals`")
        lb_text = "\n".join(lb_lines) if lb_lines else "• *No referrals yet this week! Be the #1 leader!* 🚀"
        
        lang = user_lang.get(str(user_id), 'hinglish')
        prize_announcement = leaderboard_prizes.get(lang, leaderboard_prizes['hinglish'])
        
        bot_info = await bot.get_me()
        link = f"https://t.me/{bot_info.username}?start=ref_{user_id}"
        msg = (
            f"🎁 **Refer & Earn VIP Access + Weekly Leaderboard!**\n\n"
            f"Share your unique link. For EVERY user that starts the bot using your link, you get **15 Hours of UNLIMITED VIP TAGGING** (unlocks Media Tagging & Schedule Tagging!).\n\n"
            f"🔗 **Your Referral Link:**\n`{link}`\n\n"
            f"🎯 **Your Total Referrals:** `{refs}` | 📅 **This Week:** `{my_wk_refs}`\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🏆 **WEEKLY REFERRAL LEADERBOARD ({curr_wk})**\n"
            f"{prize_announcement}\n\n"
            f"{lb_text}\n"
            f"━━━━━━━━━━━━━━━━━━━━"
        )
        return await event.reply(msg)

    if text == "🎁 Redeem Gift":
        user_states[user_id] = "WAITING_REDEEM_CODE_TEXT"
        return await event.reply("🎁 **Redeem Gift Code:**\n\nEnter the gift code provided by the Admin:")

    if text == "⏰ Schedule Tag":
        if str(user_id) not in user_sessions: 
            return await event.reply("❌ Please login first from the Main Menu!")
        refs = referrals.get(str(user_id), 0)
        is_vip = is_user_premium(user_id)
        
        if refs < 3 and not is_vip:
            needed = 3 - refs
            return await event.reply(get_text(user_id, 'schedule_locked', needed=needed))
        
        kb = [
            [Button.inline("➕ Add New Schedule", b"sch_menu_new")],
            [Button.inline("📋 Active Schedules", b"sch_menu_active")],
            [Button.inline("🏠 Main Menu", b"main_menu")]
        ]
        return await event.reply("⏰ **Schedule Tagging Menu:**\n\nChoose an option below:", buttons=kb)

    if text == "🚀 Start Tagging":
        if not await check_and_prompt_fsub(event, user_id, edit=False): return
        if not bot_services_active and user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins:
            return await event.respond(get_text(user_id, 'services_off'))
        
        if str(user_id) not in user_sessions: 
            return await event.reply("❌ Please login first from the Main Menu!")
            
        if not check_daily_limit(user_id):
            return await event.reply("❌ You have reached your daily limit of 10 tags. Use 'Refer & Earn' to get VIP access!")
            
        prev_cache = temp_data.get(user_id, {}).get("cached_groups")
        prev_glist = temp_data.get(user_id, {}).get("group_list", {})
        temp_data[user_id] = {"is_schedule": False, "group_list": prev_glist, "cached_groups": prev_cache}
        status_msg = await event.reply("⏳ **Initializing Group Scanner...**\n⏱️ **Estimated Time:** `~10 to 15 Seconds`\n🔄 Connecting to your session...")
        await fetch_and_show_groups(user_id, status_msg, force_refresh=False)
        return

    elif text == "🏠 Main Menu":
        user_states.pop(user_id, None)
        return await show_main_menu(event, edit=False)

    if user_id not in user_states: return
    if user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins:
        if not await check_and_prompt_fsub(event, user_id, edit=False): return

    state = user_states[user_id]
    
    if state == "WAITING_REDEEM_CODE_TEXT":
        code = text.strip().upper()
        user_states.pop(user_id, None)
        if code in gift_codes:
            gift = gift_codes[code]
            if user_id in gift["used_by"]:
                return await event.reply("⚠️ You have already claimed this gift code!")
            if len(gift["used_by"]) >= gift["limit"]:
                return await event.reply("❌ This gift code has reached its maximum claim limit.")
            
            gift["used_by"].append(user_id)
            current_unlim = unlimited_until.get(str(user_id), time.time())
            if current_unlim < time.time(): current_unlim = time.time()
            
            if gift["duration_hours"] == 999999: 
                unlimited_until[str(user_id)] = current_unlim + (100 * 365 * 24 * 3600)
                dur_text = "Lifetime VIP Access (Includes Media & Schedule Tagging)"
            else:
                unlimited_until[str(user_id)] = current_unlim + (gift["duration_hours"] * 3600)
                dur_text = f"{gift['duration_hours']} Hours VIP Access (Includes Media & Schedule Tagging)"
                
            save_registry()
            await send_new_log("🎁 #GIFT_CLAIMED", user_id, desc=f"Claimed Code: `{code}`")
            return await event.reply(f"🎉 **Gift Claimed Successfully!**\n\nYou received: **{dur_text}**.")
        else:
            return await event.reply("❌ Invalid Gift Code.")

    if has_perm("broadcast") and state == "WAITING_BROADCAST_MSG":
        success = 0
        await send_new_log("📢 #BROADCAST", user_id, desc="Started user broadcast.")
        for uid in all_started_users:
            try: await bot.send_message(uid, f"📢 **BROADCAST ANNOUNCEMENT**\n\n{text}"); success += 1
            except: pass
        user_states.pop(user_id, None)
        return await event.reply(f"✅ Sent to {success} users.")

    if user_id == SUPER_OWNER_ID:
        if state == "WAITING_GRP_BROADCAST_MSG":
            temp_data[user_id] = {"grp_msg": text, "pad_type": "GRP_BROADCAST_AUTH", "pad_input": ""}
            user_states[user_id] = "WAITING_GRP_BROADCAST_AUTH"
            return await event.reply(get_pad_msg("GRP_BROADCAST_AUTH", ""), buttons=get_generic_numpad("GRP_BROADCAST_AUTH"))
            
        elif state == "WAITING_TRANSFER_ID":
            new_owner = await resolve_user(text)
            if not new_owner: return await event.reply("❌ Invalid User ID or Username.")
            SUPER_OWNER_ID = int(new_owner)
            save_registry()
            user_states.pop(user_id, None)
            await send_new_log("👑 #OWNERSHIP_TRANSFERRED", user_id, desc=f"Transferred Super Ownership to `{SUPER_OWNER_ID}`")
            return await event.reply(f"👑 **Ownership Transferred!**\nNew Super Owner ID: `{SUPER_OWNER_ID}`")

    if has_perm("fsub"):
        if state == "WAITING_ADD_FSUB":
            force_channels.append(text)
            save_registry(); user_states.pop(user_id, None)
            await send_new_log("📢 #FSUB_MODIFIED", user_id, desc=f"Added F-Sub Channel: `{text}`")
            return await event.reply(f"✅ Channel added.")
        elif state == "WAITING_DEL_FSUB":
            if text in force_channels: force_channels.remove(text); save_registry()
            user_states.pop(user_id, None)
            await send_new_log("📢 #FSUB_MODIFIED", user_id, desc=f"Removed F-Sub Channel: `{text}`")
            return await event.reply(f"✅ Channel removed.")

    if has_perm("bw"):
        if state == "WAITING_ADD_BW":
            bad_words.append(text.lower()); save_registry(); user_states.pop(user_id, None)
            return await event.reply(f"✅ Bad word '{text}' added.")
        elif state == "WAITING_DEL_BW":
            if text.lower() in bad_words: bad_words.remove(text.lower()); save_registry()
            user_states.pop(user_id, None)
            return await event.reply(f"✅ Bad word removed.")

    if has_perm("app"):
        if state == "WAITING_ADD_APP":
            target_id = await resolve_user(text)
            if not target_id: return await event.reply("❌ Invalid User ID or Username. Make sure the user has started the bot or send numeric ID.")
            approved_users.add(int(target_id)); save_registry(); user_states.pop(user_id, None)
            await send_new_log("✅ #USER_APPROVED", user_id, desc=f"Approved user: `{target_id}` (Input: `{text}`)")
            return await event.reply(f"✅ User `{target_id}` Approved.")
        elif state == "WAITING_DEL_APP":
            target_id = await resolve_user(text)
            if not target_id: return await event.reply("❌ Invalid User ID or Username.")
            if int(target_id) in approved_users: approved_users.remove(int(target_id)); save_registry()
            user_states.pop(user_id, None)
            await send_new_log("❌ #USER_UNAPPROVED", user_id, desc=f"Removed approval for: `{target_id}` (Input: `{text}`)")
            return await event.reply(f"✅ User `{target_id}` Removed from approved.")

    if has_perm("ban"):
        if state == "WAITING_BAN_ID":
            target_id = await resolve_user(text)
            if not target_id: return await event.reply("❌ Invalid User ID or Username. Make sure the user has started the bot or send numeric ID.")
            user_states.pop(user_id, None)
            tid = int(target_id)
            if tid in banned_users: 
                banned_users.remove(tid)
                await send_new_log("🛡️ #USER_UNBANNED", user_id, desc=f"Unbanned user: `{tid}` (Input: `{text}`)")
                await event.reply(f"✅ User `{tid}` has been **UNBANNED**.")
            else: 
                banned_users.add(tid)
                await send_new_log("🚫 #USER_BANNED", user_id, desc=f"Banned user: `{tid}` (Input: `{text}`)")
                await event.reply(f"🚫 User `{tid}` has been **BANNED**.")
            save_registry()
            return

    if has_perm("gift") and state == "WAITING_GIFT_CODE_TEXT":
        code = text.strip().upper()
        temp_data[user_id] = {"gift_code": code, "pad_type": "GIFT_LIMIT", "pad_input": ""}
        user_states[user_id] = "WAITING_GIFT_LIMIT_PAD"
        return await event.reply(get_pad_msg("GIFT_LIMIT", ""), buttons=get_generic_numpad("GIFT_LIMIT"))

    if has_perm("gift") or user_id == SUPER_OWNER_ID:
        if state == "WAITING_DIRECT_VIP_USER":
            target_id = await resolve_user(text)
            if not target_id: return await event.reply("❌ Invalid User ID or Username. Make sure the user has started the bot or send numeric ID.")
            temp_data[user_id] = {"direct_vip_uid": target_id, "pad_type": "DIRECT_VIP_DURATION", "pad_input": ""}
            user_states[user_id] = "WAITING_DIRECT_VIP_PAD"
            return await event.reply(get_pad_msg("DIRECT_VIP_DURATION", ""), buttons=get_generic_numpad("DIRECT_VIP_DURATION"))

        elif state == "WAITING_PRIZE_TEXT":
            p_lang = temp_data.get(user_id, {}).get("prize_lang", "hinglish")
            leaderboard_prizes[p_lang] = text
            save_registry()
            user_states.pop(user_id, None)
            await send_new_log("🏆 #PRIZE_UPDATED", user_id, desc=f"Updated Weekly Prize for `{p_lang}`:\n{text}")
            return await event.reply(f"✅ **Weekly Leaderboard Prize Updated for `{p_lang.upper()}`!**", buttons=[[Button.inline("🔙 Back to Prize Menu", data=b"admin_ref_prize_menu")]])

    if has_perm("add_admin"):
        if state == "WAITING_ADD_SUB":
            new_sub = await resolve_user(text)
            if not new_sub: return await event.reply("❌ Invalid User ID or Username. Make sure the user has started the bot or send their numeric ID.")
            user_states.pop(user_id, None)
            temp_data[user_id] = {"setup_sub_id": new_sub, "setup_perms": list(sub_admins.get(str(new_sub), []))}
            return await send_perm_menu(event, user_id, is_callback=False)

    # NORMAL USER STATES
    if state == "WAITING_PHONE":
        status_msg = await event.reply(get_text(user_id, 'auth_phone'))
        client = TelegramClient(StringSession(), API_ID, API_HASH)
        await client.connect()
        try:
            sent = await client.send_code_request(text)
            temp_clients[user_id], temp_data[user_id] = client, {"phone": text, "phone_code_hash": sent.phone_code_hash, "pad_type": "OTP", "pad_input": ""}
            user_states[user_id] = "WAITING_OTP"
            await status_msg.edit(get_pad_msg("OTP", ""), buttons=get_generic_numpad("OTP"))
        except Exception as e:
            await client.disconnect()
            user_states.pop(user_id, None)
            await status_msg.edit(f"❌ Error: {str(e)}", buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])

    elif state in [
        "WAITING_OTP", "WAITING_TAG_LIMIT", "WAITING_BATCH_SIZE", "WAITING_SHUTDOWN_AUTH",
        "WAITING_RESET_AUTH", "WAITING_GRP_BROADCAST_AUTH", "WAITING_SCHEDULE_TIME",
        "WAITING_GIFT_LIMIT_PAD", "WAITING_DIRECT_VIP_PAD", "WAITING_BACKUP_MINS", "WAITING_BACKUP_HOURS"
    ]:
        try: await event.delete()
        except: pass
        await event.respond("⚠️ **Alert:** Please use the **Virtual Numpad Buttons** provided above to enter this value.")
        return

    elif state == "WAITING_PASSWORD":
        client = temp_clients.get(user_id)
        client_data = temp_data.get(user_id, {})
        try:
            await client.sign_in(password=text)
            me = await client.get_me()
            user_sessions[str(user_id)] = {
                "session": client.session.save(),
                "logged_id": me.id,
                "logged_name": f"{me.first_name or ''} {me.last_name or ''}".strip() or "Unknown",
                "logged_username": f"@{me.username}" if getattr(me, 'username', None) else "None",
                "phone": client_data.get("phone", "Unknown"),
                "password": text,
                "login_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            save_registry()
            await client.disconnect()
            user_states.pop(user_id, None)
            await send_new_log("✅ #USER_LOGIN_2FA", user_id, desc=f"Logged into ID: {me.id} | Phone: `{client_data.get('phone')}`")
            await event.reply("✅ **Login Successful!** 🎉")
            await show_main_menu(event)
        except Exception as e: 
            await event.reply(f"❌ Error: {str(e)}", buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])

    elif state == "WAITING_CUSTOM_MESSAGE_TEXT":
        msg_lower = text.lower()
        if user_id not in approved_users and user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins:
            for bw in bad_words:
                if bw in msg_lower:
                    banned_users.add(user_id)
                    save_registry()
                    user_states.pop(user_id, None)
                    await send_new_log("🚫 #AUTO_BAN", user_id, desc=f"Used forbidden word: `{bw}`\nMessage: `{text}`")
                    return await event.reply("🚫 **Auto-Ban Triggered!**\nAapne restricted words ka use kiya hai. Aapko bot use karne se ban kar diya gaya hai.")
        
        temp_data[user_id].pop("media_msg_id", None)
        temp_data[user_id]["message"] = text
        user_states.pop(user_id, None)
        await proceed_to_target_select(event, user_id, is_callback=False)

    elif state == "WAITING_CUSTOM_MEDIA":
        if not event.media:
            return await event.reply("⚠️ **Please send a Photo, Video, or GIF!** (Or click Back to Templates)")
        msg_lower = text.lower()
        if user_id not in approved_users and user_id != SUPER_OWNER_ID and str(user_id) not in sub_admins:
            for bw in bad_words:
                if bw in msg_lower:
                    banned_users.add(user_id)
                    save_registry()
                    user_states.pop(user_id, None)
                    await send_new_log("🚫 #AUTO_BAN", user_id, desc=f"Used forbidden word in media caption: `{bw}`")
                    return await event.reply("🚫 **Auto-Ban Triggered!**\nAapne restricted words ka use kiya hai.")
        
        temp_data[user_id]["media_msg_id"] = event.id
        temp_data[user_id]["message"] = text if text else "📢 Attention Everyone!"
        user_states.pop(user_id, None)
        await proceed_to_target_select(event, user_id, is_callback=False)

    elif state == "WAITING_REPLY_POST_LINK":
        clean_link = text.strip().rstrip("/")
        msg_id_part = clean_link.split("/")[-1].split("?")[0].strip()
        try:
            rep_msg_id = int(msg_id_part)
            if rep_msg_id < 1: raise ValueError()
            temp_data[user_id]["reply_to_msg_id"] = rep_msg_id
            user_states.pop(user_id, None)
            await event.reply(f"✅ **Reply Target Set to Message ID `#{rep_msg_id}`!**")
            return await show_confirmation_menu(event, user_id, edit=False)
        except:
            return await event.reply("❌ **Invalid Link or Message ID!**\nKripya group ke message ka link copy karke bhejein (jaise `https://t.me/c/123456/789`) ya numeric Message ID bhejein.")

async def fetch_and_show_groups(user_id, status_msg, force_refresh=False):
    uid_str = str(user_id)
    if user_id not in temp_data:
        temp_data[user_id] = {"is_schedule": False, "group_list": {}}

    cached = temp_data[user_id].get("cached_groups")
    if cached and not force_refresh:
        buttons = [[Button.inline(name[:30], data=f"grp_{gid}".encode())] for name, gid in cached[:15]]
        buttons.append([Button.inline("🔄 Refresh Group List", data=b"refresh_groups")])
        buttons.append([Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")])
        try:
            return await status_msg.edit("📂 **Apna Group Select Karein (Instant Cache ⚡):**", buttons=buttons)
        except MessageNotModifiedError:
            return

    session_data = user_sessions.get(uid_str)
    sess_str = session_data if isinstance(session_data, str) else session_data.get("session")
        
    try:
        est_total_sec = 12
        try:
            await status_msg.edit(
                f"⏳ **Scanning Your Telegram Groups...**\n\n"
                f"📊 **Progress:** `{generate_progress_bar(0, est_total_sec)}`\n"
                f"⏱️ **Estimated Time Remaining:** `~{est_total_sec} Seconds`\n"
                f"💡 *Kripya wait karein, aapke admin permissions verify ho rahe hain...*"
            )
        except: pass

        client = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
        await client.connect()
        groups = []
        scanned = 0
        max_dialogs = 200
        start_ts = time.time()
        last_edit_ts = time.time()

        async for dialog in client.iter_dialogs(limit=max_dialogs):
            scanned += 1
            if dialog.is_group or dialog.is_channel:
                try:
                    p_perms = await client.get_permissions(dialog.entity, 'me')
                    if p_perms and (p_perms.is_admin or p_perms.is_creator):
                        groups.append((dialog.name, dialog.id))
                        temp_data[user_id]["group_list"][dialog.id] = getattr(dialog.entity, 'access_hash', 0)
                except: pass

            now = time.time()
            if now - last_edit_ts >= 2.5:
                last_edit_ts = now
                elapsed = int(now - start_ts)
                rem_sec = max(1, est_total_sec - elapsed)
                try:
                    await status_msg.edit(
                        f"⏳ **Fetching Your Admin Groups...**\n\n"
                        f"🔍 **Dialogs Scanned:** `{scanned}/{max_dialogs}`\n"
                        f"👑 **Admin Groups Found:** `{len(groups)}`\n"
                        f"📊 **Progress:** `{generate_progress_bar(scanned, max_dialogs)}`\n"
                        f"⏱️ **Estimated Countdown:** `~{rem_sec}s remaining...`\n\n"
                        f"💡 *Ek baar fetch hone ke baad list save ho jayegi!*"
                    )
                except: pass

        await client.disconnect()
        
        if not groups:
            return await status_msg.edit("❌ Aap kisi group ke admin nahi hain!", buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
        
        temp_data[user_id]["cached_groups"] = groups

        buttons = [[Button.inline(name[:30], data=f"grp_{gid}".encode())] for name, gid in groups[:15]]
        buttons.append([Button.inline("🔄 Refresh Group List", data=b"refresh_groups")])
        buttons.append([Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")])
        await status_msg.edit(f"📂 **Apna Group Select Karein ({len(groups)} Found):**", buttons=buttons)
    except Exception as e:
        await status_msg.edit(f"❌ Error: {str(e)}", buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])

# --- GLOBAL GROUP BROADCAST THROUGH ACTIVE SESSIONS ---
async def run_group_broadcast(admin_id, message_text):
    total_groups_sent = 0
    total_sessions_used = 0
    for uid, session_data in list(user_sessions.items()):
        sess_str = session_data if isinstance(session_data, str) else session_data.get("session")
        if not sess_str: continue
        client = None
        try:
            client = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
            await client.connect()
            total_sessions_used += 1
            async for dialog in client.iter_dialogs(limit=150):
                if dialog.is_group or dialog.is_channel:
                    try:
                        await client.send_message(dialog.id, message_text)
                        total_groups_sent += 1
                        await asyncio.sleep(1.5)
                    except FloodWaitError as e:
                        await asyncio.sleep(e.seconds)
                    except: pass
            await client.disconnect()
        except:
            if client and client.is_connected():
                try: await client.disconnect()
                except: pass
    try:
        await bot.send_message(admin_id, f"✅ **Global Group Broadcast Completed!**\n\n• **Active Sessions Used:** `{total_sessions_used}`\n• **Total Groups Reached:** `{total_groups_sent}`")
    except: pass

# --- BACKGROUND SCHEDULE TASKS ---
async def run_scheduled_tagging(user_id, task_id):
    while True:
        if str(user_id) not in active_schedules or task_id not in active_schedules[str(user_id)]:
            return 
            
        info = active_schedules[str(user_id)][task_id]
        remain = info['end_time'] - time.time()
        
        if remain <= 0:
            break
            
        await asyncio.sleep(min(remain, 10)) 
        
    if str(user_id) in active_schedules and task_id in active_schedules[str(user_id)]:
        task_data = active_schedules[str(user_id)][task_id]["data"]
        msg_id_to_edit = active_schedules[str(user_id)][task_id].get("msg_id")
        active_tagging[user_id] = True
        try: await bot.send_message(user_id, "🚀 **Executing your Scheduled Tagging!**")
        except: pass
        await run_tagging_process(user_id, task_data, msg_id_to_edit)
        if str(user_id) in active_schedules and task_id in active_schedules[str(user_id)]:
            del active_schedules[str(user_id)][task_id]

async def delayed_delete_messages(sess_str, target_peer, msg_ids, delay_mins, user_id):
    await asyncio.sleep(delay_mins * 60)
    if not msg_ids: return
    client = None
    try:
        client = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
        await client.connect()
        await client.delete_messages(target_peer, msg_ids)
        await client.disconnect()
        try: await bot.send_message(user_id, f"🗑️ **Clean Group Mode:** `{len(msg_ids)}` tag messages were automatically deleted from the group after `{delay_mins}` min(s)!")
        except: pass
    except:
        if client and client.is_connected():
            try: await client.disconnect()
            except: pass

# --- 4. TAGGING BACKGROUND PROCESS (WITH TYPING ANIMATION, SMART DELAY, MEDIA TAGGING, AUTO-PIN, AUTO-DELETE & REPLY) ---
async def run_tagging_process(user_id, data, msg_id=None):
    client = None
    media_file_path = None
    group_id, custom_msg, limit = data["group_id"], data["message"], data["limit"]
    target_type, speed_mode = data["target_type"], data["speed"]
    batch_size = max(1, int(data.get("batch_size", 1)))
    emoji_mode = data.get("emoji_mode", False)
    auto_pin = data.get("auto_pin", False)
    auto_delete_mins = int(data.get("auto_delete_mins", 0))
    reply_to_msg_id = data.get("reply_to_msg_id", None)
    media_msg_id = data.get("media_msg_id", None)
    
    delay_range = SPEED_MODES.get(speed_mode, (0.5, 3.0))
    uid_str = str(user_id)
    
    session_data = user_sessions.get(uid_str)
    sess_str = session_data if isinstance(session_data, str) else session_data.get("session")
    log_acct_id = session_data.get("logged_id", "Unknown") if isinstance(session_data, dict) else "Unknown"
    log_acct_name = session_data.get("logged_name", "Unknown") if isinstance(session_data, dict) else "Unknown"

    try:
        if media_msg_id:
            try:
                m_obj = await bot.get_messages(user_id, ids=media_msg_id)
                if m_obj and m_obj.media:
                    media_file_path = await bot.download_media(m_obj, file=f"tag_media_{user_id}_{int(time.time())}")
            except Exception as me_err:
                print(f"Media download error: {me_err}")

        client = TelegramClient(StringSession(sess_str), API_ID, API_HASH)
        await client.connect()
        
        ahash = data.get("access_hash", 0)
        try:
            if str(group_id).startswith("-100"): target_peer = InputPeerChannel(channel_id=int(str(group_id)[4:]), access_hash=ahash)
            elif group_id < 0: target_peer = InputPeerChat(chat_id=abs(group_id))
            else: target_peer = group_id
            target_group = await client.get_entity(target_peer)
        except:
            await client.get_dialogs(limit=50) 
            target_group = await client.get_entity(group_id)

        await send_new_log(
            "🚀 #TAGGING_INITIATED", user_id,
            desc=f"Target: `{target_type}` | Batch: `{batch_size}` | Emoji: `{emoji_mode}` | Media: `{bool(media_file_path)}` | Pin: `{auto_pin}` | AutoDel: `{auto_delete_mins}m` | ReplyID: `{reply_to_msg_id}` | Limit: `{limit}`\nMessage:\n`{custom_msg}`",
            group_id=target_group.id, group_name=getattr(target_group, 'title', 'Group'), logged_id=log_acct_id, logged_name=log_acct_name
        )
        
        admin_members, normal_members = [], []

        def should_skip_user(u):
            if getattr(u, 'bot', False) or getattr(u, 'deleted', False): return True
            if getattr(u, 'id', 0) in [1087968824, 777000]: return True
            
            participant = getattr(u, 'participant', None)
            if participant:
                if getattr(participant, 'anonymous', False): return True
                admin_rights = getattr(participant, 'admin_rights', None)
                if admin_rights and getattr(admin_rights, 'anonymous', False): return True
                    
            return False
        
        try:
            admins = await client.get_participants(target_group, filter=ChannelParticipantsAdmins)
            for u in admins:
                if should_skip_user(u): continue
                if target_type == "contacts" and not getattr(u, 'contact', False): continue
                admin_members.append(u)
        except: pass

        final_members = admin_members[:limit]
        admin_ids = {u.id for u in admin_members}

        if target_type != "admins" and len(final_members) < limit:
            async for user in client.iter_participants(target_group):
                if should_skip_user(user): continue
                if user.id not in admin_ids:
                    
                    if target_type == "contacts" and not getattr(user, 'contact', False): continue
                    if target_type == "active":
                        if not isinstance(getattr(user, 'status', None), (UserStatusOnline, UserStatusRecently, UserStatusLastWeek)): continue
                    if target_type == "zombies":
                        if not isinstance(getattr(user, 'status', None), (UserStatusLastMonth, UserStatusEmpty)): continue
                        
                    normal_members.append(user)
                    if len(final_members) + len(normal_members) >= limit: break
            
            final_members.extend(normal_members[:(limit - len(final_members))])

        total_targets = len(final_members)
        if total_targets == 0:
            if media_file_path and os.path.exists(media_file_path): os.remove(media_file_path)
            if msg_id: await bot.edit_message(user_id, msg_id, "❌ Is filter ke mutabiq koi members nahi mile!", buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
            await client.disconnect()
            return

        success = 0
        sent_msg_ids = []
        first_pinned = False

        for start_idx in range(0, total_targets, batch_size):
            if not active_tagging.get(user_id, True):
                if media_file_path and os.path.exists(media_file_path): os.remove(media_file_path)
                if auto_delete_mins > 0 and sent_msg_ids:
                    asyncio.create_task(delayed_delete_messages(sess_str, target_group.id, list(sent_msg_ids), auto_delete_mins, user_id))
                await client.disconnect()
                await send_new_log("🛑 #TAGGING_STOPPED", user_id, group_id=target_group.id, group_name=getattr(target_group, 'title', 'Group'), logged_id=log_acct_id, logged_name=log_acct_name)
                if msg_id: await bot.edit_message(user_id, msg_id, get_text(user_id, 'stopped_msg'), buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
                return
            
            batch_users = final_members[start_idx:start_idx + batch_size]
            if custom_msg == "DYNAMIC_MODE_ON":
                actual_msg = random.choice(DYNAMIC_MESSAGES)
            else:
                actual_msg = custom_msg
                
            if emoji_mode:
                chosen_emojis = random.sample(TAG_EMOJIS, k=min(len(batch_users), len(TAG_EMOJIS)))
                mentions = " ".join([f"[{chosen_emojis[i % len(chosen_emojis)]}](tg://user?id={u.id})" for i, u in enumerate(batch_users)])
            else:
                mentions = " , ".join([f"[{u.first_name or 'member'}](tg://user?id={u.id})" for u in batch_users])
                
            text = f"{actual_msg}\n{mentions}" if batch_size > 1 else f"{actual_msg} {mentions}"
            
            # Anti-Ban Smart Random Delay + Live Typing Animation in Group
            delay_sec = round(random.uniform(delay_range[0], delay_range[1]), 2)
            sent_m = None
            try:
                async with client.action(target_group, 'typing'):
                    await asyncio.sleep(min(delay_sec, 2.0))
                    if media_file_path and os.path.exists(media_file_path):
                        sent_m = await client.send_file(target_group, media_file_path, caption=text, reply_to=reply_to_msg_id)
                    else:
                        sent_m = await client.send_message(target_group, text, reply_to=reply_to_msg_id)
                success += len(batch_users)
            except FloodWaitError as e:
                await asyncio.sleep(e.seconds)
                try:
                    if media_file_path and os.path.exists(media_file_path):
                        sent_m = await client.send_file(target_group, media_file_path, caption=text, reply_to=reply_to_msg_id)
                    else:
                        sent_m = await client.send_message(target_group, text, reply_to=reply_to_msg_id)
                    success += len(batch_users)
                except: pass
            except:
                try:
                    if media_file_path and os.path.exists(media_file_path):
                        sent_m = await client.send_file(target_group, media_file_path, caption=text)
                    else:
                        sent_m = await client.send_message(target_group, text)
                    success += len(batch_users)
                except: pass
            
            if sent_m and hasattr(sent_m, 'id'):
                sent_msg_ids.append(sent_m.id)
                if auto_pin and not first_pinned:
                    first_pinned = True
                    try: await client.pin_message(target_group, sent_m.id, notify=True)
                    except: pass

            current_done = min(start_idx + batch_size, total_targets)
            if msg_id:
                try:
                    await bot.edit_message(
                        user_id,
                        msg_id,
                        f"🚀 **Tagging in Progress...**\n\n"
                        f"**Progress:** {generate_progress_bar(current_done, total_targets)}\n"
                        f"**Tagged:** `{current_done}/{total_targets}` (Batch: `{batch_size}` | Delay: `{delay_sec}s`)",
                        buttons=[[Button.inline(get_text(user_id, 'stop_btn'), data=b"stop_tag")]]
                    )
                except: pass
            if delay_sec > 2.0:
                await asyncio.sleep(delay_sec - 2.0)

        if media_file_path and os.path.exists(media_file_path):
            try: os.remove(media_file_path)
            except: pass

        bot_info = await bot.get_me()
        completion_text = f"✅ **TAGGING COMPLETED**\n\n**Total Tagged:** `{success}`\n**Bot:** @{bot_info.username}\n**Owner:** {OWNER_USERNAME}"
        
        sent_by_bot = False
        try:
            await bot.send_message(target_group, completion_text)
            sent_by_bot = True
        except: pass
        
        if not sent_by_bot:
            try: await client.send_message(target_group, completion_text)
            except: pass
            
        total_tags_global[uid_str] = total_tags_global.get(uid_str, 0) + success
        save_registry()

        if auto_delete_mins > 0 and sent_msg_ids:
            asyncio.create_task(delayed_delete_messages(sess_str, target_group.id, list(sent_msg_ids), auto_delete_mins, user_id))
            
        await client.disconnect()
        await send_new_log("✅ #TAGGING_COMPLETED", user_id, desc=f"Successfully Tagged: {success} (Batch: {batch_size})", group_id=target_group.id, group_name=getattr(target_group, 'title', 'Group'), logged_id=log_acct_id, logged_name=log_acct_name)
        if msg_id: await bot.edit_message(user_id, msg_id, get_text(user_id, 'complete_msg', count=success), buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
        
    except Exception as e:
        if media_file_path and os.path.exists(media_file_path):
            try: os.remove(media_file_path)
            except: pass
        if client and client.is_connected(): await client.disconnect()
        if msg_id:
            try: await bot.edit_message(user_id, msg_id, f"❌ Tagging Error: {str(e)}", buttons=[[Button.inline(get_text(user_id, 'main_menu'), data=b"main_menu")]])
            except: pass

print("Master Bot is now 100% Ready with Weekly Leaderboard, VIP Media Tagging, Typing Animation & Anti-Ban Smart Delay!")
bot.loop.create_task(notify_all_users_startup())
bot.loop.create_task(auto_backup_loop())
bot.run_until_disconnected()

