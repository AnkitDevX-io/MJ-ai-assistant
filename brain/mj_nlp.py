# brain/mj_nlp.py
# MJ — Full NLP Brain Module
# 1. Intent Detection — understand meaning not just keywords
# 2. Sentiment Analysis — real emotion detection
# 3. Entity Extraction — auto detect names, places, times
# 4. Hindi/Indic Language Understanding
# 5. Context Awareness — understand 'it', 'that', 'her'

import re
import os
import json
import time
from datetime import datetime
from collections import defaultdict

HOME      = os.path.expanduser("~")
CTX_FILE  = os.path.join(HOME, ".mj_nlp_context.json")


# ══════════════════════════════════════════════════════════════════════════════
#  1. INTENT DETECTION
#  Understands what Ankit MEANS — not just what he says
# ══════════════════════════════════════════════════════════════════════════════

# Intent categories with ALL possible ways Ankit might say them
INTENT_PATTERNS = {

    # ── System control ─────────────────────────────────────────────────────
    "open_app": [
        r"open\s+(.+)", r"launch\s+(.+)", r"start\s+(.+)",
        r"fire up\s+(.+)", r"run\s+(.+)", r"(.+)\s+kholo",
        r"(.+)\s+chalao", r"show me\s+(.+)", r"bring up\s+(.+)",
    ],
    "close_app": [
        r"close\s+(?!music|song|playing|the music)(.+)",
        r"quit\s+(.+)", r"exit\s+(.+)",
        r"kill\s+(?!music|song)(.+)",
        r"shut\s+(.+)\s+down",
        r"(.+)\s+band karo",
        r"terminate\s+(.+)",
    ],
    "play_music": [
        r"play\s+(.+)", r"(.+)\s+baja", r"put on\s+(.+)",
        r"i want to hear\s+(.+)", r"play me\s+(.+)",
        r"(.+)\s+laga", r"music sunao", r"kuch baja",
        r"i'm in the mood for\s+(.+)",
    ],
    "stop_music": [
        r"stop\s+(the\s+)?music",
        r"stop\s+(the\s+)?song",
        r"stop\s+(the\s+)?audio",
        r"stop\s+playing",
        r"pause\s+(the\s+)?music",
        r"pause\s+(the\s+)?song",
        r"music\s+(band|rok|stop|roko|bandh)",
        r"gaana\s+(band|rok|stop|roko|bandh)",
        r"mute\s+(the\s+)?music",
        r"enough\s+music",
        r"turn\s+off\s+(the\s+)?music",
        r"music\s+off",
        r"no\s+music",
        r"kill\s+(the\s+)?music",
        r"shut\s+up\s+music",
    ],
    "volume_control": [
        r"(volume|sound)\s+(up|down|increase|decrease|louder|softer|higher|lower)",
        r"(louder|softer|quieter)", r"(turn|make)\s+it\s+(louder|quieter)",
        r"(volume|awaaz)\s+(badha|kam)\s*(karo|do)?",
        r"increase\s+(volume|sound|awaaz)", r"decrease\s+(volume|sound)",
    ],

    # ── Information ────────────────────────────────────────────────────────
    "get_weather": [
        r"weather\s+(in|at|for)?\s*(.+)?", r"how('s| is) the weather",
        r"what('s| is) the temperature", r"is it (hot|cold|raining)",
        r"should i (carry|bring|take) (umbrella|jacket|raincoat)",
        r"mausam\s+(kaisa|kya)\s+(hai)?", r"(.+)\s+mein\s+mausam",
        r"it('s| is) (hot|cold|warm|humid) today",
    ],
    "get_time": [
        r"what (time|is the time)", r"current time",
        r"kitne\s+baje\s+(hain|hai)?", r"time\s+(kya|batao)",
        r"tell me the time", r"what's the time",
    ],
    "get_date": [
        r"what (day|date|is today)", r"today's date",
        r"aaj (kaun sa din|kya date)", r"which day is (it|today)",
        r"what day is (it|today)",
    ],
    "get_news": [
        r"(latest|recent|today's)?\s*(news|headlines|updates)",
        r"what('s| is) happening", r"kya\s+(ho\s+raha|chal\s+raha)",
        r"tell me (about )?news", r"any news",
    ],
    "get_stock": [
        r"(stock|share)\s+(price|rate)\s+(of\s+)?(.+)",
        r"how is (.+) (stock|share|performing)",
        r"(.+) (stock|share) (price|rate|value)",
        r"market (update|status|how is it)",
        r"nifty|sensex",
    ],

    # ── Files & Folders ────────────────────────────────────────────────────
    "create_folder": [
        r"(create|make|new)\s+(a\s+)?folder\s+(.+)",
        r"(.+)\s+(naam ka|named)\s+folder\s+(banao|create)",
        r"folder\s+(banao|bana)\s+(.+)",
        r"mkdir\s+(.+)",
    ],
    "create_file": [
        r"(create|make|new)\s+(a\s+)?file\s+(.+)",
        r"(.+)\s+file\s+(banao|create|make)",
    ],
    "open_folder": [
        r"open\s+(.+)\s+folder", r"show\s+(.+)\s+folder",
        r"(.+)\s+folder\s+(kholo|open)", r"go to\s+(.+)\s+folder",
    ],
    "delete_file": [
        r"delete\s+(.+)", r"remove\s+(.+)", r"(.+)\s+(hatao|delete)",
        r"get rid of\s+(.+)", r"trash\s+(.+)",
    ],

    # ── Communication ──────────────────────────────────────────────────────
    "send_whatsapp": [
        r"(whatsapp|message|text)\s+(\w+)\s+(.+)",
        r"send\s+(message|text|whatsapp)\s+to\s+(\w+)\s+(.+)",
        r"(\w+)\s+ko\s+(message|text|whatsapp)\s+(karo|bhejo|do)\s+(.+)",
        r"(\w+)\s+ko\s+bol\s+(.+)",
        r"tell\s+(\w+)\s+(.+)",
    ],
    "read_messages": [
        r"(read|check|show)\s+(my\s+)?(messages|notifications|whatsapp)",
        r"any (new\s+)?(messages|notifications)",
        r"koi\s+(message|notification)\s+(aaya|hai)",
        r"what did (.+) send", r"(.+) ne\s+kya\s+bheja",
    ],

    # ── Productivity ───────────────────────────────────────────────────────
    "set_reminder": [
        r"remind me\s+(to\s+|about\s+|that\s+)?(.+)\s+(at|in)\s+(.+)",
        r"(set|add)\s+(a\s+)?reminder\s+(.+)",
        r"don't let me forget\s+(.+)",
        r"(.+)\s+(yaad|reminder)\s+(dilana|set karo)",
        r"alarm\s+(lagao|set)\s+(.+)",
    ],
    "set_goal": [
        r"i (want|need|have) to\s+(learn|study|practice|build|complete)\s+(.+)",
        r"my goal is\s+(.+)", r"i('m going to| will)\s+(.+)\s+every (day|week)",
        r"track\s+(my\s+)?(.+)\s+(goal|habit|progress)",
        r"mujhe\s+(.+)\s+(seekhna|karna|banana)\s+(hai|chahiye)",
    ],

    # ── Emotional / Conversational ─────────────────────────────────────────
    "feeling_sad": [
        r"i('m| am) (feeling\s+)?(sad|lonely|alone|depressed|down|low)",
        r"i (miss|am missing)\s+(.+)",
        r"(can't|cannot) sleep", r"overthinking",
        r"(dil|man)\s+(dukha|udaas|nahi lag raha)",
        r"(akela|akeli)\s+(feel|hun|mahsoos)",
        r"yaad\s+(aa\s+rahi|aa\s+raha)\s+(hai)?",
        r"rona\s+(chahta|chahti)\s+(hun|hoon)",
        r"heart\s+(break|hurt|pain)",
    ],
    "feeling_happy": [
        r"i('m| am) (feeling\s+)?(happy|great|amazing|excited|good|wonderful)",
        r"(good|great|amazing)\s+news", r"i did it",
        r"i('ve)? (achieved|completed|finished|passed|got)",
        r"khush\s+(hun|hoon)", r"(maza|maja)\s+(aa\s+raha|aaya)",
        r"proud of (myself|me)",
    ],
    "feeling_tired": [
        r"i('m| am) (feeling\s+)?(tired|exhausted|sleepy|drained|thaka)",
        r"(so\s+)?(tired|sleepy|exhausted)",
        r"(thaka|thaki)\s+(hua|hui)\s+(hun|hoon)?",
        r"my (eyes|head|body) (hurt|ache|hurts)",
        r"need (a\s+)?rest", r"need (to\s+)?sleep",
    ],
    "asking_for_help": [
        r"(help|assist|support)\s+me\s+(with\s+)?(.+)",
        r"how (do|can|should) i\s+(.+)",
        r"i (don't|do not) know (how to\s+)?(.+)",
        r"explain\s+(.+)\s+(to me|please)?",
        r"(.+)\s+(samjhao|explain karo|batao)",
        r"i('m)?\s+(stuck|confused)\s+(on|with|in)?\s+(.+)",
    ],

    # ── Health & Wellness ──────────────────────────────────────────────────
    "take_break": [
        r"(i need|need|take)\s+(a\s+)?break",
        r"(tired|exhausted)\s+(of coding|of working|of studying)",
        r"my (eyes|back|neck|head) (hurt|ache|is hurting)",
        r"been (working|coding|studying)\s+(for\s+)?(too\s+)?long",
    ],

    # ── Screen & Vision ────────────────────────────────────────────────────
    "read_screen": [
        r"(read|explain|describe|what('s| is) on)\s+(my\s+)?screen",
        r"what does this (say|mean|show)",
        r"(read|explain)\s+this\s+(error|code|message|document)",
        r"screen\s+(par\s+kya\s+hai|padho)",
    ],

    # ── Git / Dev ──────────────────────────────────────────────────────────
    "git_commit": [
        r"(commit|save)\s+(my\s+)?(code|changes|work)",
        r"git\s+commit\s+(.*)?",
        r"push\s+(my\s+)?(code|changes)\s+(to\s+github)?",
        r"code\s+(commit|save|push)\s+(karo|do)",
    ],

    # ── System info ────────────────────────────────────────────────────────
    "system_check": [
        r"(how('s| is)|check)\s+(my\s+)?(laptop|system|computer|pc)",
        r"(battery|ram|cpu|storage|temperature|temp)\s+(status|level|usage|how much)?",
        r"(kitni|how much)\s+(battery|ram|storage)\s+(bachi|left|hai|remaining)",
        r"laptop\s+(kaisa|kya haal)\s+(hai|chal raha)?",
    ],
}


def detect_intent(text):
    """
    Detect what Ankit intends to do from natural speech.
    Returns (intent, confidence, matched_groups) or (None, 0, None)
    """
    t = text.lower().strip()

    best_intent    = None
    best_confidence= 0
    best_groups    = None

    for intent, patterns in INTENT_PATTERNS.items():
        for pattern in patterns:
            try:
                m = re.search(pattern, t, re.IGNORECASE)
                if m:
                    # Confidence based on how much of the text matched
                    match_len  = len(m.group(0))
                    text_len   = len(t)
                    confidence = match_len / text_len

                    if confidence > best_confidence:
                        best_confidence = confidence
                        best_intent     = intent
                        best_groups     = m.groups()
            except re.error:
                continue

    if best_confidence > 0.2:
        return best_intent, round(best_confidence, 2), best_groups

    return None, 0, None


def intent_to_command(intent, groups, original_text):
    """
    Convert detected intent + groups back to a normalized command
    that execute_command can understand.
    """
    if not intent:
        return original_text

    g = groups or ()

    mapping = {
        "open_app":      lambda: f"open {g[0]}" if g else original_text,
        "close_app":     lambda: f"close {g[0]}" if g else original_text,
        "play_music":    lambda: f"play {g[0]}" if g else "play music",
        "stop_music":    lambda: "stop music",
        "get_weather":   lambda: f"weather in {g[-1]}" if g and g[-1] else "weather in my location",
        "get_time":      lambda: "what time is it",
        "get_date":      lambda: "what is today",
        "get_news":      lambda: "latest news",
        "create_folder": lambda: f"create folder {g[-1]}" if g else original_text,
        "create_file":   lambda: f"create file {g[-1]}" if g else original_text,
        "open_folder":   lambda: f"open {g[0]} folder" if g else original_text,
        "send_whatsapp": lambda: original_text,
        "set_reminder":  lambda: original_text,
        "read_screen":   lambda: "read my screen",
        "git_commit":    lambda: "git commit",
        "system_check":  lambda: "check my laptop",
        "take_break":    lambda: None,  # handle emotionally
    }

    fn = mapping.get(intent)
    if fn:
        result = fn()
        return result if result else original_text

    return original_text


# ══════════════════════════════════════════════════════════════════════════════
#  2. SENTIMENT ANALYSIS — real emotion detection
# ══════════════════════════════════════════════════════════════════════════════

# Weighted emotion lexicon — more specific = higher weight
EMOTION_LEXICON = {
    "joy": {
        "words": [
            ("ecstatic", 1.0), ("thrilled", 0.9), ("amazing", 0.85),
            ("fantastic", 0.85), ("wonderful", 0.8), ("happy", 0.8),
            ("excited", 0.75), ("great", 0.7), ("good", 0.6),
            ("glad", 0.65), ("pleased", 0.65), ("proud", 0.8),
            ("love it", 0.85), ("i did it", 0.9), ("achieved", 0.85),
            ("khush", 0.8), ("maza aaya", 0.85), ("bahut acha", 0.8),
        ]
    },
    "sadness": {
        "words": [
            ("devastated", 1.0), ("heartbroken", 1.0), ("miserable", 0.95),
            ("depressed", 0.9), ("crying", 0.9), ("cry", 0.8),
            ("lonely", 0.85), ("alone", 0.75), ("sad", 0.8),
            ("miss her", 0.9), ("miss prachi", 0.95), ("missing her", 0.9),
            ("hurt", 0.75), ("pain", 0.7), ("empty", 0.8),
            ("worthless", 0.95), ("hopeless", 0.95), ("give up", 0.9),
            ("can't sleep", 0.85), ("overthinking", 0.8),
            ("udaas", 0.8), ("akela", 0.75), ("dil dukha", 0.9),
            ("yaad aa rahi", 0.9), ("rona chahta", 0.95),
        ]
    },
    "anger": {
        "words": [
            ("furious", 1.0), ("angry", 0.85), ("frustrated", 0.8),
            ("annoyed", 0.7), ("irritated", 0.7), ("fed up", 0.8),
            ("hate", 0.75), ("sick of", 0.75),
            ("gussa", 0.8), ("pareshan", 0.7),
        ]
    },
    "fear": {
        "words": [
            ("scared", 0.85), ("afraid", 0.85), ("worried", 0.75),
            ("anxious", 0.8), ("nervous", 0.7), ("panic", 0.9),
            ("dar lag raha", 0.85), ("tension", 0.7),
        ]
    },
    "tiredness": {
        "words": [
            ("exhausted", 0.95), ("drained", 0.9), ("sleepy", 0.8),
            ("tired", 0.8), ("fatigue", 0.85), ("no energy", 0.85),
            ("thaka", 0.8), ("neend aa rahi", 0.85),
        ]
    },
    "stress": {
        "words": [
            ("stressed", 0.9), ("overwhelmed", 0.95), ("pressure", 0.75),
            ("too much", 0.65), ("can't handle", 0.9), ("deadline", 0.6),
            ("exam", 0.55), ("results", 0.5),
            ("tension", 0.7), ("stress hai", 0.85),
        ]
    },
}

# Negation words — flip sentiment if preceded by these
NEGATION_WORDS = [
    "not", "no", "never", "don't", "doesn't", "didn't", "isn't",
    "wasn't", "can't", "won't", "nahi", "na", "mat"
]

# Intensifiers — multiply emotion score
INTENSIFIERS = {
    "very": 1.3, "really": 1.3, "so": 1.2, "extremely": 1.5,
    "totally": 1.4, "absolutely": 1.4, "completely": 1.4,
    "bahut": 1.3, "zyada": 1.2, "bilkul": 1.4,
}


def analyze_sentiment(text):
    """
    Deep sentiment analysis — returns emotion scores dict.
    {emotion: score} where score is 0.0-1.0
    """
    t      = text.lower()
    words  = t.split()
    scores = defaultdict(float)

    for emotion, data in EMOTION_LEXICON.items():
        for phrase, weight in data["words"]:
            if phrase in t:
                # Check for negation in surrounding 3 words
                phrase_idx = t.find(phrase)
                context    = t[max(0, phrase_idx-20):phrase_idx]
                negated    = any(neg in context for neg in NEGATION_WORDS)

                # Check for intensifier
                intensifier = 1.0
                for word in words:
                    if word in INTENSIFIERS:
                        intensifier = INTENSIFIERS[word]
                        break

                score = weight * intensifier
                if negated:
                    # Negation flips to opposite emotion
                    if emotion == "sadness":
                        scores["joy"]     += score * 0.5
                    elif emotion == "joy":
                        scores["sadness"] += score * 0.5
                else:
                    scores[emotion] += score

    # Normalize scores to 0-1
    if scores:
        max_score = max(scores.values())
        if max_score > 0:
            scores = {k: min(1.0, v / max_score) for k, v in scores.items()}

    return dict(scores)


def get_dominant_emotion(text):
    """
    Get the single strongest emotion from text.
    Returns (emotion, confidence) or ('neutral', 0)
    """
    scores = analyze_sentiment(text)
    if not scores:
        return "neutral", 0.0

    dominant = max(scores, key=scores.get)
    confidence = scores[dominant]

    if confidence < 0.3:
        return "neutral", confidence

    return dominant, round(confidence, 2)


def get_mj_response_tone(emotion, confidence):
    """
    Based on emotion, return how MJ should respond.
    Returns tone hint string for system prompt.
    """
    if confidence < 0.3:
        return ""

    tones = {
        "sadness":   "Ankit is feeling sad or emotional. Be very gentle, warm, and supportive. Listen first, don't rush to fix. Use soft tone.",
        "joy":       "Ankit is happy and excited! Match his energy — be enthusiastic, celebratory, use exclamations!",
        "anger":     "Ankit is frustrated. Be calm, understanding, don't add to the frustration. Acknowledge his feelings first.",
        "fear":      "Ankit seems worried or anxious. Be reassuring and calm. Tell him everything will be okay.",
        "tiredness": "Ankit is tired. Keep responses short and gentle. Suggest rest. Don't overwhelm him.",
        "stress":    "Ankit is stressed. Be calm, practical, help him break things down. One step at a time.",
    }
    return tones.get(emotion, "")


# ══════════════════════════════════════════════════════════════════════════════
#  3. ENTITY EXTRACTION — auto detect names, places, times, numbers
# ══════════════════════════════════════════════════════════════════════════════

# Known entities from Ankit's world
# All name variations included — NLP matches any form STT produces
KNOWN_PEOPLE = [
    # Girlfriend
    "prachi", "prachee", "praachi", "parachi", "praci",
    # Best friends
    "dhanashri", "dhanashree", "dhanasri", "dhanshri", "danashri",
    "gauri", "gowri", "gouri", "gauree", "gawri", "gori",
    "amishaa", "amisha", "amesha", "ameesha", "amisa",
    # Other friends
    "siya", "sia", "seya", "siyaa",
    "rajesh", "rajish", "rajeesh",
    "aarti", "arti", "arthi",
    "bhagyshri", "bhagyashri", "bhagashri",
    "sandy", "sandhya",
    "traya",
    # Family
    "mom", "dad", "bhai", "didi", "aai", "baba",
    "sir", "madam", "teacher", "professor",
]

# Canonical names — maps any variation to correct spelling
CANONICAL_NAMES = {
    "prachee": "Prachi", "praachi": "Prachi", "parachi": "Prachi",
    "dhanashree": "Dhanashri", "dhanasri": "Dhanashri",
    "dhanshri": "Dhanashri", "danashri": "Dhanashri",
    "gowri": "Gauri", "gouri": "Gauri", "gawri": "Gauri", "gori": "Gauri",
    "amesha": "Amishaa", "ameesha": "Amishaa", "amisa": "Amishaa",
    "amisha": "Amishaa",
    "sia": "Siya", "seya": "Siya", "siyaa": "Siya",
    "rajish": "Rajesh", "rajeesh": "Rajesh",
    "arti": "Aarti", "arthi": "Aarti",
}

KNOWN_PLACES = [
    "nagpur", "amravati", "pune", "mumbai", "delhi", "akola",
    "college", "home", "hostel", "library", "canteen", "class",
    "temple", "swami samarth", "desktop", "documents", "downloads",
]

KNOWN_APPS = [
    "youtube", "whatsapp", "instagram", "firefox", "chrome", "brave",
    "vscode", "vs code", "terminal", "spotify", "discord", "telegram",
    "netflix", "hotstar", "vlc", "calculator", "file manager",
    "notepad", "gedit", "python", "jupyter",
]

TIME_PATTERNS = [
    r"(\d{1,2})\s*(?::|\.)\s*(\d{2})\s*(am|pm)?",  # 6:30pm
    r"(\d{1,2})\s*(am|pm)",                          # 6pm
    r"(morning|afternoon|evening|night|midnight|noon)",
    r"in\s+(\d+)\s+(minutes?|hours?|days?|weeks?)",
    r"(tomorrow|yesterday|today|tonight)",
    r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
    r"(\d+)\s+(minutes?|hours?)\s+ago",
]

NUMBER_PATTERNS = [
    r"\b(\d+(?:\.\d+)?)\s*(percent|%|degrees?|rupees?|rs\.?)\b",
    r"\b(\d+)\b",
]


def extract_entities(text):
    """
    Extract all named entities from text.
    Returns dict with people, places, apps, times, numbers.
    """
    t       = text.lower()
    entities= {
        "people":  [],
        "places":  [],
        "apps":    [],
        "times":   [],
        "numbers": [],
        "unknown": [],
    }

    # People — with canonical name correction
    for person in KNOWN_PEOPLE:
        if person in t:
            # Use canonical name if available
            canonical = CANONICAL_NAMES.get(person, person.title())
            if canonical not in entities["people"]:
                entities["people"].append(canonical)

    # Places
    for place in KNOWN_PLACES:
        if place in t:
            entities["places"].append(place)

    # Apps
    for app in KNOWN_APPS:
        if app in t:
            entities["apps"].append(app)

    # Times
    for pattern in TIME_PATTERNS:
        matches = re.findall(pattern, t, re.IGNORECASE)
        for m in matches:
            time_str = " ".join(str(x) for x in m if x).strip()
            if time_str and time_str not in entities["times"]:
                entities["times"].append(time_str)

    # Numbers
    for pattern in NUMBER_PATTERNS:
        matches = re.findall(pattern, t)
        for m in matches:
            num_str = " ".join(str(x) for x in m if x).strip()
            if num_str and num_str not in entities["numbers"]:
                entities["numbers"].append(num_str)

    # Unknown proper nouns — capitalized words not in known lists
    words = text.split()
    for i, word in enumerate(words):
        clean = re.sub(r'[^\w]', '', word)
        if (clean and clean[0].isupper() and
            clean.lower() not in KNOWN_PEOPLE and
            clean.lower() not in KNOWN_PLACES and
            clean.lower() not in KNOWN_APPS and
            len(clean) > 2 and i > 0):
            entities["unknown"].append(clean)

    return entities


# ══════════════════════════════════════════════════════════════════════════════
#  4. HINDI/INDIC LANGUAGE UNDERSTANDING
# ══════════════════════════════════════════════════════════════════════════════

# Full Hindi → English translation for common sentences
HINDI_SENTENCES = {
    # Greetings
    "kya haal hai":         "how are you",
    "kya chal raha hai":    "what's going on",
    "sab theek hai":        "everything is fine",
    "main theek hun":       "i am fine",
    "kaise ho":             "how are you",
    "namaste":              "hello",

    # Emotional
    "dil nahi lag raha":    "i don't feel like doing anything",
    "bahut bura lag raha":  "feeling very bad",
    "khush hun main":       "i am happy",
    "pareshan hun":         "i am worried",
    "thaka hua hun":        "i am tired",
    "neend aa rahi":        "feeling sleepy",
    "akela feel ho raha":   "feeling alone",
    "yaad aa rahi hai":     "missing someone",
    "rona chahta hun":      "want to cry",
    "gussa aa raha":        "feeling angry",
    "tension ho rahi":      "feeling stressed",

    # Commands
    "mujhe batao":          "tell me",
    "kuch karo":            "do something",
    "help karo":            "please help",
    "samjhao mujhe":        "explain to me",
    "sun rahi ho":          "are you listening",
    "kya kar rahi ho":      "what are you doing",
    "band karo":            "stop or close",
    "shuru karo":           "start",
    "ruko":                 "wait or stop",

    # Questions
    "kya time hua":         "what time is it",
    "kaun sa din hai":      "what day is it",
    "mausam kaisa hai":     "how is the weather",
    "kya news hai":         "what is the news",
    "battery kitni hai":    "how much battery",
}

# Common Hindi word → English mapping (single words)
HINDI_WORD_MAP = {
    "aur": "and", "lekin": "but", "kyunki": "because",
    "agar": "if", "toh": "then", "phir": "then",
    "karo": "do", "karna": "to do", "kiya": "did",
    "chahiye": "need/want", "chahta": "want",
    "hai": "is", "hain": "are", "tha": "was",
    "mujhe": "i need", "meri": "my", "mera": "my",
    "tumhe": "you need", "teri": "your", "tera": "your",
    "yahan": "here", "wahan": "there",
    "abhi": "now", "baad": "later", "pehle": "before",
    "kal": "tomorrow", "aaj": "today", "parso": "day after tomorrow",
    "subah": "morning", "dopahar": "afternoon",
    "shaam": "evening", "raat": "night",
    "jaldi": "quickly", "dheere": "slowly",
    "bahut": "very", "thoda": "a little", "zyada": "more",
    "sab": "all", "kuch": "some", "koi": "someone",
    "haan": "yes", "nahi": "no", "shayad": "maybe",
    "theek": "okay/fine", "accha": "good/okay",
    "shukriya": "thank you", "please": "please",
}


def translate_hindi(text):
    """
    Translate Hindi/Hinglish to English for better understanding.
    Returns (translated_text, was_translated)
    """
    t = text.lower().strip()
    translated = t
    changed    = False

    # Try full sentence matches first (most accurate)
    for hindi, english in sorted(HINDI_SENTENCES.items(),
                                  key=lambda x: len(x[0]), reverse=True):
        if hindi in translated:
            translated = translated.replace(hindi, english)
            changed    = True

    # Word-level translation for remaining Hindi words
    words = translated.split()
    result_words = []
    for word in words:
        clean_word = re.sub(r'[^\w]', '', word)
        if clean_word in HINDI_WORD_MAP:
            result_words.append(HINDI_WORD_MAP[clean_word])
            changed = True
        else:
            result_words.append(word)

    translated = " ".join(result_words)
    return translated, changed


def detect_language(text):
    """
    Detect if text is Hindi, English, or Hinglish.
    Returns: 'hindi', 'english', 'hinglish'
    """
    t = text.lower()
    hindi_count   = 0
    english_count = 0

    # Count Hindi words
    for word in HINDI_WORD_MAP.keys():
        if word in t:
            hindi_count += 1
    for phrase in HINDI_SENTENCES.keys():
        if phrase in t:
            hindi_count += 3  # phrases count more

    # Count English words (common ones)
    english_words = [
        "the", "is", "are", "was", "were", "have", "has", "will",
        "can", "could", "would", "should", "do", "does", "did",
        "open", "close", "play", "stop", "create", "delete", "show",
    ]
    for word in english_words:
        if f" {word} " in f" {t} ":
            english_count += 1

    if hindi_count > 3 and english_count < 2:
        return "hindi"
    elif hindi_count > 0 and english_count > 0:
        return "hinglish"
    else:
        return "english"


# ══════════════════════════════════════════════════════════════════════════════
#  5. CONTEXT AWARENESS — understand 'it', 'that', 'her', 'there'
# ══════════════════════════════════════════════════════════════════════════════

def load_context():
    if os.path.exists(CTX_FILE):
        try:
            with open(CTX_FILE) as f:
                return json.load(f)
        except:
            pass
    return {
        "last_app":     None,
        "last_file":    None,
        "last_folder":  None,
        "last_person":  None,
        "last_place":   None,
        "last_action":  None,
        "last_topic":   None,
        "last_result":  None,
        "conversation": [],   # last 5 exchanges
    }


def save_context(ctx):
    with open(CTX_FILE, "w") as f:
        json.dump(ctx, f, indent=2)


def update_context(command, result, entities=None):
    """Update context after each command."""
    ctx = load_context()

    # Update last entities
    if entities:
        if entities.get("apps"):
            ctx["last_app"]    = entities["apps"][0]
        if entities.get("people"):
            ctx["last_person"] = entities["people"][0]
        if entities.get("places"):
            ctx["last_place"]  = entities["places"][0]

    # Update from command keywords
    c = command.lower()
    if "folder" in c:
        # Extract folder name
        m = re.search(r'(?:folder|directory)\s+(\w+)', c)
        if m:
            ctx["last_folder"] = m.group(1)
    if "file" in c:
        m = re.search(r'file\s+(\S+\.\w+)', c)
        if m:
            ctx["last_file"] = m.group(1)

    ctx["last_action"] = command[:50]
    ctx["last_result"] = result[:80] if result else None

    # Keep conversation history
    ctx["conversation"].append({
        "cmd":    command[:60],
        "result": result[:60] if result else None,
        "time":   datetime.now().strftime("%H:%M")
    })
    ctx["conversation"] = ctx["conversation"][-5:]

    save_context(ctx)


def resolve_pronouns(text, ctx=None):
    """
    Replace pronouns with actual entities from context.
    'open it' → 'open vscode' (if last_app was vscode)
    'message her' → 'message Prachi' (if last_person was Prachi)
    'go there' → 'open Desktop folder' (if last_place was Desktop)
    """
    if ctx is None:
        ctx = load_context()

    t       = text.lower().strip()
    result  = t
    changed = False

    # "it" → last app or file or folder
    if re.search(r'\bit\b', t):
        replacement = ctx.get("last_app") or ctx.get("last_file") or ctx.get("last_folder")
        if replacement:
            result  = re.sub(r'\bit\b', replacement, result)
            changed = True

    # "that" → last topic or app
    if re.search(r'\bthat\b', t):
        replacement = ctx.get("last_topic") or ctx.get("last_app")
        if replacement:
            result  = re.sub(r'\bthat\b', replacement, result)
            changed = True

    # "her" / "him" → last person
    if re.search(r'\b(her|him|them)\b', t):
        replacement = ctx.get("last_person")
        if replacement:
            result  = re.sub(r'\b(her|him|them)\b', replacement, result)
            changed = True

    # "there" → last place
    if re.search(r'\bthere\b', t):
        replacement = ctx.get("last_place") or ctx.get("last_folder")
        if replacement:
            result  = re.sub(r'\bthere\b', replacement, result)
            changed = True

    # "same" / "again" → repeat last command
    if any(w in t for w in ["same again", "do it again", "repeat that", "same thing"]):
        last_cmd = ctx.get("last_action")
        if last_cmd:
            return last_cmd, True

    if changed:
        print(f"[Context]: '{text}' → '{result}'")

    return result, changed


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN NLP PIPELINE — processes every command through all 5 stages
# ══════════════════════════════════════════════════════════════════════════════

def process(text, last_result=None):
    """
    Full NLP pipeline — run every command through this.

    Returns:
    {
        "original":    original text,
        "processed":   cleaned/translated/resolved text,
        "intent":      detected intent,
        "confidence":  intent confidence,
        "emotion":     dominant emotion,
        "emotion_conf":emotion confidence,
        "entities":    extracted entities,
        "language":    detected language,
        "tone_hint":   how MJ should respond,
        "normalized":  command ready for execute_command
    }
    """
    result = {
        "original":     text,
        "processed":    text,
        "intent":       None,
        "confidence":   0,
        "emotion":      "neutral",
        "emotion_conf": 0,
        "entities":     {},
        "language":     "english",
        "tone_hint":    "",
        "normalized":   text,
    }

    if not text or not text.strip():
        return result

    # ── Step 1: Detect language ───────────────────────────────────────────────
    result["language"] = detect_language(text)

    # ── Step 2: Translate Hindi → English if needed ───────────────────────────
    if result["language"] in ["hindi", "hinglish"]:
        translated, was_translated = translate_hindi(text)
        if was_translated:
            result["processed"] = translated
            print(f"[NLP Hindi]: '{text}' → '{translated}'")

    processed = result["processed"]

    # ── Step 3: Resolve pronouns from context ─────────────────────────────────
    ctx = load_context()
    if last_result:
        ctx["last_result"] = last_result
    resolved, was_resolved = resolve_pronouns(processed, ctx)
    if was_resolved:
        result["processed"] = resolved
        processed = resolved

    # ── Step 4: Extract entities ──────────────────────────────────────────────
    result["entities"] = extract_entities(processed)

    # ── Step 5: Detect intent ─────────────────────────────────────────────────
    intent, confidence, groups = detect_intent(processed)
    result["intent"]     = intent
    result["confidence"] = confidence

    # ── Step 6: Analyze sentiment/emotion ────────────────────────────────────
    emotion, emotion_conf = get_dominant_emotion(text)  # use original for emotion
    result["emotion"]      = emotion
    result["emotion_conf"] = emotion_conf
    result["tone_hint"]    = get_mj_response_tone(emotion, emotion_conf)

    # ── Step 7: Normalize to command ─────────────────────────────────────────
    if intent and confidence > 0.3:
        normalized = intent_to_command(intent, groups, processed)
        if normalized:
            result["normalized"] = normalized
    else:
        result["normalized"] = processed

    return result


def get_nlp_summary(nlp_result):
    """Debug summary of NLP processing."""
    r = nlp_result
    return (
        f"Language: {r['language']} | "
        f"Intent: {r['intent']} ({r['confidence']}) | "
        f"Emotion: {r['emotion']} ({r['emotion_conf']}) | "
        f"Entities: {r['entities']}"
    )
