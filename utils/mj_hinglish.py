# utils/mj_hinglish.py
# MJ — Hinglish Support Module
# Makes MJ understand and speak naturally in Hindi+English mix

import re

# ══════════════════════════════════════════════════════════════════════════════
#  HINGLISH WORD MAP — common Hindi words → English meaning for understanding
# ══════════════════════════════════════════════════════════════════════════════

HINDI_TO_ENGLISH = {
    # Greetings
    "kya haal":         "how are you",
    "kya chal raha":    "what's going on",
    "kya ho raha":      "what's happening",
    "sab theek":        "everything okay",
    "theek hun":        "i'm fine",
    "bilkul theek":     "absolutely fine",
    "nahi theek":       "not okay",
    "thoda theek":      "a little okay",

    # Commands
    "khol":             "open",
    "band kar":         "close",
    "baja":             "play",
    "rok":              "stop",
    "bhej":             "send",
    "likh":             "write",
    "bana":             "create",
    "dikhao":           "show",
    "batao":            "tell me",
    "dhundo":           "search",
    "chalao":           "run",
    "suno":             "listen",
    "dekho":            "look",
    "hatao":            "remove",
    "band karo":        "close",
    "kholo":            "open",

    # Emotions
    "bahut acha":       "very good",
    "bahut bura":       "very bad",
    "dil dukha":        "heart hurts",
    "dukhi hun":        "i am sad",
    "khush hun":        "i am happy",
    "thaka hun":        "i am tired",
    "pareshan hun":     "i am worried",
    "akela hun":        "i am alone",
    "akela feel":       "feeling alone",
    "yaad aa rahi":     "i am missing",
    "miss kar raha":    "i am missing",
    "ro raha":          "crying",
    "rona chahta":      "want to cry",
    "dar lag raha":     "feeling scared",
    "gussa hun":        "i am angry",

    # Questions
    "kya time":         "what time",
    "kaun sa din":      "what day",
    "kitna bajaa":      "what time is it",
    "mausam kaisa":     "how is the weather",
    "kaisa chal raha":  "how is it going",
    "kya kar raha":     "what are you doing",
    "kya hua":          "what happened",
    "kyun":             "why",
    "kaise":            "how",
    "kab":              "when",
    "kahan":            "where",
    "kaun":             "who",
    "kitna":            "how much",

    # System commands
    "volume badha":     "volume up",
    "volume kam kar":   "volume down",
    "screenshot le":    "screenshot",
    "folder bana":      "create folder",
    "file bana":        "create file",
    "message bhej":     "send message",
    "gaana baja":       "play music",
    "gaana rok":        "stop music",
    "laptop band kar":  "shutdown",
    "restart kar":      "restart",
    "lock kar":         "lock screen",

    # Common words
    "bhai":             "bro",
    "yaar":             "friend",
    "abhi":             "right now",
    "baad mein":        "later",
    "jaldi":            "quickly",
    "thoda":            "a little",
    "bahut":            "very",
    "aur":              "and",
    "lekin":            "but",
    "matlab":           "meaning",
    "sach mein":        "really",
    "pakka":            "definitely",
    "bilkul":           "absolutely",
    "haan":             "yes",
    "nahi":             "no",
    "maybe":            "maybe",
    "kal":              "tomorrow",
    "aaj":              "today",
    "raat":             "night",
    "subah":            "morning",
    "dopahar":          "afternoon",
    "shaam":            "evening",
}

# ══════════════════════════════════════════════════════════════════════════════
#  HINGLISH RESPONSE PHRASES — MJ uses these naturally in replies
# ══════════════════════════════════════════════════════════════════════════════

# MJ sprinkles these Hindi phrases into her English responses
# based on context — feels natural, not forced
MJ_HINGLISH_PHRASES = {
    "agreement":    ["haan bilkul", "sahi bola", "ekdum sahi", "pakka"],
    "support":      ["main hun na", "don't worry yaar", "sab theek hoga", "I'm here na"],
    "excitement":   ["arre waah", "kya baat hai", "amazing yaar", "sach mein"],
    "sympathy":     ["yaar I get it", "bura laga sunke", "main samajh sakti hun"],
    "casual":       ["haan haan", "achha achha", "okay yaar", "theek hai"],
    "affirmation":  ["done bhai", "ho gaya", "kar diya", "sorted"],
    "question":     ["kya hua", "sab theek?", "batao na", "kya scene hai"],
}

# ══════════════════════════════════════════════════════════════════════════════
#  CORE FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def translate_hinglish_to_english(text):
    """
    Convert Hindi/Hinglish commands to English so MJ can understand them.
    Works on partial matches too — 'volume badha do' → 'volume up do'
    """
    result = text.lower().strip()

    # Sort by length descending so longer phrases match first
    sorted_map = sorted(HINDI_TO_ENGLISH.items(), key=lambda x: len(x[0]), reverse=True)

    for hindi, english in sorted_map:
        if hindi in result:
            result = result.replace(hindi, english)

    return result


def is_hinglish(text):
    """Detect if the text contains Hindi/Hinglish words."""
    text_lower = text.lower()
    hindi_words = list(HINDI_TO_ENGLISH.keys()) + [
        "kar", "hai", "hun", "ho", "kya", "mera", "tera",
        "yaar", "bhai", "nahi", "haan", "abhi", "wala",
        "mujhe", "tumhe", "usse", "inhe", "unhe"
    ]
    return any(word in text_lower for word in hindi_words)


def add_hinglish_flavor(response, context="casual"):
    """
    Add a natural Hinglish phrase to MJ's response.
    Only adds ONE phrase max — keeps it natural not overdone.
    """
    import random

    phrases = MJ_HINGLISH_PHRASES.get(context, MJ_HINGLISH_PHRASES["casual"])
    phrase   = random.choice(phrases)

    # Add phrase naturally — sometimes at start, sometimes at end
    position = random.choice(["start", "end"])
    if position == "start":
        return f"{phrase}, {response}"
    else:
        return f"{response} {phrase}."


def build_hinglish_system_addition():
    """
    Returns extra instructions for MJ's system prompt
    to enable natural Hinglish responses.
    """
    return """
HINGLISH MODE — ACTIVE:
- Ankit speaks in Hinglish (Hindi + English mix) — understand both
- You can respond in Hinglish naturally — mix Hindi casual words into English
- Use words like: "yaar", "bhai", "haan", "nahi", "sahi", "pakka", "achha"
- Example response: "haan yaar, done! Folder ban gaya on your desktop."
- Example response: "sab theek hai, main hun na. Don't worry."
- Example response: "arre waah, that's amazing! I'm so proud of you yaar."
- NEVER use full Hindi sentences — keep it mixed and natural
- Only add Hindi words when it feels natural — don't force it
- Match Ankit's energy — if he's casual, be casual; if serious, be clear"""


# ══════════════════════════════════════════════════════════════════════════════
#  VOICE IMPROVEMENTS — better TTS with emotion
# ══════════════════════════════════════════════════════════════════════════════

def get_voice_speed_for_context(text, mood="neutral"):
    """
    Adjust speaking speed based on context.
    Piper TTS supports length_scale for speed control.
    """
    text_lower = text.lower()

    # Slow down for emotional/serious content
    if any(w in text_lower for w in ["sad", "sorry", "alone", "miss", "hurt"]):
        return 1.3  # slower — more gentle

    # Speed up for excited/confirmation responses
    if any(w in text_lower for w in ["done", "opened", "playing", "created", "sent"]):
        return 0.9  # slightly faster — confident

    if mood == "sad":
        return 1.2
    if mood == "happy":
        return 0.95

    return 1.0  # normal speed


def preprocess_text_for_tts(text):
    """
    Clean text before sending to TTS so it sounds natural.
    Removes markdown, expands abbreviations, handles Hinglish.
    """
    # Remove markdown
    text = re.sub(r'\*+', '', text)
    text = re.sub(r'#+\s', '', text)
    text = re.sub(r'\[.*?\]\(.*?\)', '', text)
    text = re.sub(r'`+', '', text)

    # Expand common abbreviations for better TTS pronunciation
    expansions = {
        "CPU":    "C P U",
        "RAM":    "RAM",
        "URL":    "U R L",
        "API":    "A P I",
        "VS":     "Visual Studio",
        "MJ":     "M J",
        "AI":     "A I",
        "UI":     "U I",
        "GB":     "gigabytes",
        "MB":     "megabytes",
        "KB":     "kilobytes",
        "km/h":   "kilometres per hour",
        "°C":     "degrees celsius",
        "%":      "percent",
    }
    for abbr, expansion in expansions.items():
        text = re.sub(r'\b' + re.escape(abbr) + r'\b', expansion, text)

    # Remove emojis (TTS can't speak them)
    text = re.sub(
        r'[\U00010000-\U0010ffff]|'
        r'[\u2600-\u26FF]|[\u2700-\u27BF]|'
        r'[\u1F300-\u1F5FF]|[\u1F600-\u1F64F]|'
        r'[\u1F680-\u1F6FF]|[\u1F700-\u1F77F]',
        '', text
    )

    # Clean up multiple spaces/newlines
    text = re.sub(r'\s+', ' ', text).strip()

    # Limit length for voice (don't speak essays)
    words = text.split()
    if len(words) > 60:
        text = ' '.join(words[:60]) + '.'

    return text