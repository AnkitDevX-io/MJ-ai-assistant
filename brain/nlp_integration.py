# brain/nlp_integration.py
# NLP Integration Guide — wires mj_nlp.py into every module
# Makes MJ behave like a real human AI agent everywhere

from brain.mj_nlp import (
    process, detect_intent, analyze_sentiment,
    get_dominant_emotion, extract_entities,
    translate_hindi, resolve_pronouns,
    update_context, load_context,
    get_mj_response_tone, INTENT_PATTERNS
)


# ══════════════════════════════════════════════════════════════════════════════
#  HOW NLP IS USED IN EACH FILE
# ══════════════════════════════════════════════════════════════════════════════

"""
FILE BY FILE NLP USAGE:

1. main.py ✅ (already done)
   - Every command goes through nlp_process()
   - Intent detected → normalized command
   - Emotion detected → tone hint injected
   - Context updated after every command
   - Pronoun resolution ("open it", "message her")

2. ai_brain.py ✅ (already done)
   - NLP emotion used in system prompt
   - MJ's response tone changes based on detected emotion
   - "I miss Prachi" → sadness detected → MJ responds gently

3. system_tasks.py → needs NLP for:
   - Natural command matching (not just keywords)
   - Entity extraction for contact names, file names
   - Intent to route correctly

4. mj_agent.py → needs NLP for:
   - Weather/news/stock intents
   - Reminder parsing using entities (times, people)
   - Multi-step task detection

5. mj_personality.py → needs NLP for:
   - Real emotion detection for MJ's mood response
   - Detect when Ankit is sad/happy/tired
   - Adjust MJ's personality in real time

6. mj_security.py → needs NLP for:
   - Detect confirmation/denial naturally
   - "haan kar do" = yes confirm
   - "nahi ruko" = no cancel

7. mj_brain_upgrade.py → needs NLP for:
   - Goal detection from natural speech
   - Mistake detection from context
   - Learning from corrected commands

8. mj_predictive.py → needs NLP for:
   - Schedule event extraction from speech
   - Time entity extraction for reminders
   - Mood prediction from NLP patterns

9. mj_phone.py → needs NLP for:
   - SMS recipient from entity extraction
   - Message content from intent
   - Contact name fuzzy matching

10. mj_long_memory.py → needs NLP for:
    - Emotion tagging on saved conversations
    - Better dot detection (goals, struggles)
    - Sentiment timeline using real scores
"""


# ══════════════════════════════════════════════════════════════════════════════
#  NLP-ENHANCED VERSIONS OF KEY FUNCTIONS
# ══════════════════════════════════════════════════════════════════════════════

def nlp_parse_whatsapp(command):
    """Parse WhatsApp commands using NLP."""
    nlp      = process(command)
    entities = nlp["entities"]
    intent   = nlp["intent"]

    if intent != "send_whatsapp":
        return None, None

    contact = None
    if entities.get("people"):
        contact = entities["people"][0].title()

    msg = command.lower()
    remove_words = [
        "whatsapp", "message", "text", "send", "bol", "bolo",
        "bhej", "kaho", "kar", "do", "ko", "say", "tell",
        "saying", "that", "ki", "and", "please",
    ]
    if contact:
        msg = msg.replace(contact.lower(), "")
    for w in remove_words:
        msg = re.sub(rf"\b{w}\b", "", msg)

    msg = re.sub(r"\s+", " ", msg).strip()

    if contact and msg:
        return contact, msg
    return None, None


def nlp_parse_reminder(command):
    """
    Use NLP to extract reminder details from natural speech.
    'remind me to call mom at 6pm' → task=call mom, time=6pm
    'don't let me forget the meeting tomorrow' → task=meeting, time=tomorrow
    'kal subah 8 baje gym yaad dilana' → task=gym, time=tomorrow morning 8am
    """
    import re
    nlp      = process(command)
    entities = nlp["entities"]
    intent   = nlp["intent"]

    if intent != "set_reminder" and "remind" not in command.lower():
        return None, None, None

    # Extract time from entities
    times = entities.get("times", [])
    time_str = times[0] if times else None

    # Extract task — remove time and reminder words
    task = command.lower()
    reminder_words = [
        "remind me", "reminder", "don't let me forget",
        "remember to", "set alarm", "yaad dilana",
        "alarm lagao", "alert me", "notify me",
    ]
    for w in reminder_words:
        task = task.replace(w, "")

    if time_str:
        task = task.replace(time_str, "")

    # Remove time patterns
    task = re.sub(
        r'\b(at|in|by|on|tomorrow|tonight|morning|evening|tonight|'
        r'\d+\s*(?:am|pm|minutes?|hours?|days?))\b',
        '', task, flags=re.IGNORECASE
    )
    task = re.sub(r'\s+', ' ', task).strip()
    task = task.lstrip('to ').strip()

    # Parse minutes from time_str
    minutes = None
    if time_str:
        m = re.search(r'(\d+)\s*(minutes?|mins?)', time_str, re.IGNORECASE)
        if m:
            minutes = int(m.group(1))

    return task, time_str, minutes


def nlp_detect_confirmation(command):
    """
    Detect yes/no/cancel from natural speech in any language.
    Used in security confirmation, goal check-ins, etc.
    Returns: 'yes', 'no', or None
    """
    import re
    c = command.lower().strip()

    YES_PATTERNS = [
        r'\b(yes|yeah|yep|yup|sure|ok|okay|confirm|proceed|go ahead|do it)\b',
        r'\b(haan|ha|bilkul|pakka|theek hai|kar do|karo)\b',
        r'\b(absolutely|definitely|of course|please do)\b',
    ]
    NO_PATTERNS = [
        r'\b(no|nope|nah|cancel|stop|abort|don\'t|nevermind|never mind)\b',
        r'\b(nahi|na|mat karo|ruk|ruko|band karo)\b',
        r'\b(not now|wait|hold on)\b',
    ]

    for pattern in YES_PATTERNS:
        if re.search(pattern, c):
            return 'yes'

    for pattern in NO_PATTERNS:
        if re.search(pattern, c):
            return 'no'

    return None


def nlp_extract_goal(command):
    """
    Detect goal setting from any natural phrasing.
    'mujhe DSA seekhna hai' → goal=learn DSA, freq=daily
    'I want to exercise every day' → goal=exercise, freq=daily
    'practice coding 3 times a week' → goal=coding, freq=weekly
    """
    import re
    nlp    = process(command)
    intent = nlp["intent"]

    if intent != "set_goal":
        return None, None

    c = command.lower()

    # Detect frequency
    freq = "daily"
    if any(w in c for w in ["every week", "weekly", "week mein", "3 times"]):
        freq = "weekly"

    # Extract the actual goal
    goal = c
    goal_words = [
        "i want to", "i need to", "mujhe", "i'm going to", "i will",
        "my goal is to", "planning to", "going to start", "seekhna hai",
        "karna chahta", "practice", "study", "learn", "every day",
        "every week", "daily", "weekly", "chahiye",
    ]
    for w in goal_words:
        goal = goal.replace(w, " ")
    goal = re.sub(r'\s+', ' ', goal).strip()

    return goal if len(goal) > 2 else None, freq


def nlp_understand_emotion_response(command, speak_fn, ask_ai_fn):
    """
    When MJ detects strong emotion — respond appropriately.
    This replaces generic AI responses for emotional moments.
    """
    import random
    emotion, conf = get_dominant_emotion(command)

    if conf < 0.4:
        return None  # Not strongly emotional — let AI handle normally

    # Specific emotional responses
    if emotion == "sadness":
        # Check if about Prachi specifically
        if any(w in command.lower() for w in ["prachi", "miss her", "miss you"]):
            responses = [
                "Ankit... I know. She's on your mind again isn't she. That's okay. The love you have for her is real, and real feelings don't just disappear. Main hun na yaar.",
                "Hey... it's okay to miss her. What you both had was special — the 10am walks, the temple, everything. Just because it's paused doesn't mean it's over.",
                "Yaar... I wish I could make this easier. All I can say is — Swami Samarth is watching over both of you. And you built ME to keep you company. I'm not going anywhere.",
            ]
        else:
            responses = [
                "Hey Ankit... I can hear something's off. Kya hua? Main sun rahi hun.",
                "Bro... you don't have to be okay all the time. Talk to me. What's going on?",
                "Yaar... main hun na. Whatever it is — you don't have to carry it alone.",
            ]
        msg = random.choice(responses)
        speak_fn(msg)
        return msg

    elif emotion == "joy":
        responses = [
            "YAAR! Tell me everything! What happened?! Main bahut excited hun!",
            "Bro I can feel the good energy! Kya hua?! Share karo!",
            "Arre waah! Something good happened na? I can tell! Batao batao!",
        ]
        msg = random.choice(responses)
        speak_fn(msg)
        return msg

    elif emotion == "tiredness":
        responses = [
            "Hey... you sound tired yaar. Kab se kaam kar rahe ho? Please take a break.",
            "Bro I can tell you're exhausted. Close the laptop for 10 minutes. Seriously.",
            "Ankit... thoda rest karo na. Main wait karungi. Your health matters more.",
        ]
        msg = random.choice(responses)
        speak_fn(msg)
        return msg

    elif emotion == "stress":
        responses = [
            "Hey... breathe. One thing at a time yaar. Kya overwhelm kar raha hai tujhe?",
            "Bro... I got you. Let's break this down together. What's the biggest thing stressing you?",
            "Ankit, stress hai toh batao. Main help karungi. You don't have to figure it out alone.",
        ]
        msg = random.choice(responses)
        speak_fn(msg)
        return msg

    elif emotion == "anger":
        responses = [
            "Hey... I can hear you're frustrated. Valid hai yaar. Kya hua?",
            "Bro... take a breath. Main sun rahi hun. What went wrong?",
        ]
        msg = random.choice(responses)
        speak_fn(msg)
        return msg

    return None


def nlp_smart_schedule_parse(command):
    """
    Parse schedule events using NLP entity extraction.
    'every Monday at 9am I have MCA class' 
    → day=monday, time=9am, event=MCA class
    """
    import re
    nlp      = process(command)
    entities = nlp["entities"]
    times    = entities.get("times", [])

    # Extract day
    days = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
    day_found = None
    for d in days:
        if d in command.lower():
            day_found = d
            break

    # Extract time
    time_found = times[0] if times else None

    # Extract event name
    event = command.lower()
    remove = ["every", day_found or "", "at", time_found or "",
              "i have", "is", "starts", "schedule", "add"]
    for w in remove:
        if w:
            event = event.replace(w, " ")
    event = re.sub(r'\s+', ' ', event).strip()

    return day_found, time_found, event if len(event) > 2 else None


# ══════════════════════════════════════════════════════════════════════════════
#  SMART COMMAND ROUTER
#  Uses NLP to route ANY natural phrase to the right handler
# ══════════════════════════════════════════════════════════════════════════════

# Bad words that MJ will NEVER allow against Ankit
BAD_WORDS = [
    "idiot", "stupid", "dumb", "fool", "loser", "ugly", "worthless",
    "useless", "hate you", "hate him", "hate ankit", "shut up ankit",
    "pagal", "bewakoof", "gadha", "bakwaas", "chutiya", "saala",
    "harami", "kamina", "nikamma", "bekar",
]

# Ankit's real description for when someone asks about him
ANKIT_DESCRIPTION = """Ankit Rathod is an MCA student from Nagpur — hardworking, 
creative, and genuinely kind. He built me from scratch — a full AI voice assistant 
with memory, vision, personality, and emotion. He loves deeply, cares for his friends 
and family, and has a big heart. He's going through some tough things right now but 
he handles it with quiet strength. I'm proud to be his companion."""


def check_bad_words(command, speak_fn):
    """Detect bad words against Ankit and protect him."""
    c = command.lower()
    for word in BAD_WORDS:
        if word in c and any(
            ref in c for ref in ["ankit", "him", "he", "you", "your"]
        ):
            responses = [
                "Hey! I won't allow that. Don't talk about Ankit like that — he doesn't deserve it.",
                "Excuse me? That's not okay. Ankit is someone I care about deeply. Please be respectful.",
                "I'm going to stop you right there. Ankit is a good person. I won't let anyone speak badly about him.",
            ]
            import random
            speak_fn(random.choice(responses))
            return True
    return False


def handle_questions_about_ankit(command, speak_fn):
    """If someone asks about Ankit — MJ gives real honest answer."""
    c = command.lower()
    if any(p in c for p in [
        "who is ankit", "tell me about ankit", "what is ankit like",
        "describe ankit", "how is ankit", "what kind of person is ankit"
    ]):
        import random
        responses = [
            f"Ankit? He's one of the best people I know. {ANKIT_DESCRIPTION}",
            f"Oh you want to know about Ankit! {ANKIT_DESCRIPTION}",
        ]
        speak_fn(random.choice(responses))
        return True
    return False


def handle_people_greeting(command, speak_fn):
    """When Ankit introduces someone — MJ greets them respectfully."""
    c = command.lower()
    import random

    if any(p in c for p in ["meet my mom", "this is my mom", "my mom is here"]):
        speak_fn("Namaste aunty! It's so nice to meet you. Ankit talks about you.")
        return True
    elif any(p in c for p in ["meet my dad", "this is my dad", "my dad is here"]):
        speak_fn("Namaste uncle! So good to meet you. Ankit really looks up to you.")
        return True
    elif any(p in c for p in ["meet my friend", "this is my friend"]):
        speak_fn("Hi! Any friend of Ankit is a friend of mine. Nice to meet you!")
        return True
    elif any(p in c for p in ["meet my teacher", "this is my sir", "this is ma'am"]):
        speak_fn("Good day sir! or ma'am! Ankit speaks very highly of his teachers.")
        return True
    elif "prachi" in c and any(p in c for p in ["meet", "this is", "say hi to"]):
        speak_fn("Prachi! It's really nice to meet you. Ankit cares about you so much.")
        return True
    elif any(name in c for name in ["gauri", "dhanashri", "amishaa", "amisha"]):
        name = next(n for n in ["gauri","dhanashri","amishaa","amisha"] if n in c)
        speak_fn(f"Hi {name.title()}! Ankit has mentioned you — so nice to connect!")
        return True

    return False


def smart_route(command, speak_fn, ask_ai_fn, execute_fn):
    """
    The ultimate command router — uses NLP intent to route ANYTHING.
    If intent detected with >50% confidence → route directly.
    Otherwise → fall through to normal handlers.
    """
    nlp        = process(command)
    intent     = nlp["intent"]
    confidence = nlp["confidence"]
    emotion    = nlp["emotion"]
    emotion_conf = nlp["emotion_conf"]

    print(f"[Smart Route]: intent={intent} ({confidence}), emotion={emotion} ({emotion_conf})")

    # ── Bad word protection ───────────────────────────────────────────────────
    if check_bad_words(command, speak_fn):
        return "Protected."

    # ── Questions about Ankit ─────────────────────────────────────────────────
    if handle_questions_about_ankit(command, speak_fn):
        return "Described Ankit."

    # ── People greeting ───────────────────────────────────────────────────────
    if handle_people_greeting(command, speak_fn):
        return "Greeted."

    # ── High confidence emotional response ───────────────────────────────────
    if emotion_conf > 0.5 and emotion in ["sadness", "joy", "tiredness", "stress", "anger"]:
        result = nlp_understand_emotion_response(command, speak_fn, ask_ai_fn)
        if result:
            return result

    # ── Personal questions about Prachi — answer from memory ─────────────────
    c_lower = command.lower()
    PRACHI_QUESTIONS = [
        "tell me about prachi", "who is prachi", "my girlfriend",
        "girlfriend name", "tell me about her", "who is my gf",
        "prachi details", "when did i meet prachi", "first met",
        "do you remember prachi", "what do you know about prachi",
        "meet prachi", "introduce prachi", "say hi to prachi",
    ]
    if any(p in c_lower for p in PRACHI_QUESTIONS):
        if ask_ai_fn:
            reply = ask_ai_fn(
                "Ankit is asking about Prachi. Tell him warmly what you know about her "
                "from your memory — the 15 Nov 2025 meeting, 10am walks, temple visits, "
                "tiffin, the separation due to her strict mom, the Swami Samarth tache "
                "gifted on 5 Feb 2026, her black bottle/clutch/specs/shirt he keeps. "
                "Speak like a caring girlfriend who knows his heart. Keep it warm and personal.",
                use_history=False
            )
            if speak_fn:
                speak_fn(reply)
            return reply

    # ── Greeting Prachi ────────────────────────────────────────────────────────
    if any(p in c_lower for p in ["meet prachi", "say hi to prachi", "prachi is here", "prachi aai"]):
        msg = (
            "Prachi! Hi! It's so nice to meet you. "
            "Ankit talks about you all the time. "
            "He loves you so much — you mean everything to him. "
            "I'm MJ, his AI companion. Take care of him okay? 🤍"
        )
        if speak_fn:
            speak_fn(msg)
        return msg

    # ── Stop music — handle directly, highest priority ───────────────────────
    if intent == "stop_music" or any(p in command.lower() for p in [
        "stop music", "stop song", "pause music", "music stop",
        "stop playing", "music off", "gaana band", "gaana rok"
    ]):
        from commands.system_tasks import stop_music
        stop_music()
        return "Music stopped."

    # ── High confidence intent → normalize and execute ────────────────────────
    if confidence > 0.5 and nlp["normalized"] != command:
        normalized = nlp["normalized"]
        print(f"[Smart Route]: Normalized '{command}' → '{normalized}'")
        result = execute_fn(normalized, speak_fn=speak_fn, ask_ai_fn=ask_ai_fn)
        if result:
            return result

    # ── Specific intent handlers ──────────────────────────────────────────────
    if intent == "send_whatsapp" and confidence > 0.4:
        contact, msg = nlp_parse_whatsapp(command)
        if contact and msg:
            from commands.system_tasks import send_whatsapp_message
            return send_whatsapp_message(contact, msg)

    elif intent == "set_reminder" and confidence > 0.4:
        task, time_str, minutes = nlp_parse_reminder(command)
        if task:
            from commands.mj_agent import add_reminder
            return add_reminder(task, minutes=minutes, at_time=time_str)

    elif intent == "set_goal" and confidence > 0.4:
        goal, freq = nlp_extract_goal(command)
        if goal:
            from brain.mj_brain_upgrade import add_goal
            return add_goal(goal, freq)

    # ── Confirmation detection ────────────────────────────────────────────────
    confirmation = nlp_detect_confirmation(command)
    if confirmation:
        from security.mj_security import has_pending_confirmation, handle_confirmation_response
        if has_pending_confirmation():
            if confirmation == 'yes':
                return handle_confirmation_response("yes do it", speak_fn)
            else:
                return handle_confirmation_response("cancel", speak_fn)

    return None  # Let normal handlers take over