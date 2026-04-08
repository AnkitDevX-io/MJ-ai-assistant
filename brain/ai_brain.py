# brain/ai_brain.py
# MJ — Ankit's personal AI companion
# Loyal, warm, emotionally intelligent — always there for him.

import ollama
import json
import os
from datetime import datetime
from config import MODEL_NAME
from brain.mj_nlp import get_dominant_emotion, get_mj_response_tone, analyze_sentiment
try:
    from brain.mj_ml_brain import get_response_style_hint, get_current_mode
    _ML_AVAILABLE = True
except ImportError:
    _ML_AVAILABLE = False
    def get_response_style_hint(): return ''
    def get_current_mode(): return 'casual'
from brain.mj_long_memory import (
    on_message_received, get_recent_context_for_prompt,
    update_profile_from_message, detect_and_save_dots
)
from brain.mj_personality import (
    get_personality_prompt_addition, get_mood_style_hint,
    drain_energy, check_tiredness, get_piper_speed
)
from utils.mj_hinglish import (
    translate_hinglish_to_english, is_hinglish,
    add_hinglish_flavor, build_hinglish_system_addition,
    preprocess_text_for_tts
)

_conversation_history = []
MAX_HISTORY = 20

MEMORY_FILE = os.path.join(os.path.expanduser("~"), ".mj_memory.json")


# ── Personal memory ───────────────────────────────────────────────────────────

def load_personal_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r") as f:
                return json.load(f)
        except:
            pass
    return {
        "name": "Ankit",
        "notes": [],
        "mood_history": [],
        "last_seen": None,
        "follow_ups": [],
    }

def save_personal_memory(memory):
    try:
        with open(MEMORY_FILE, "w") as f:
            json.dump(memory, f, indent=2)
    except Exception as e:
        print(f"[Memory save error]: {e}")

def add_memory_note(note):
    memory = load_personal_memory()
    timestamp = datetime.now().strftime("%Y-%m-%d")
    memory["notes"].append({"date": timestamp, "note": note})
    memory["notes"] = memory["notes"][-30:]
    memory["last_seen"] = timestamp
    save_personal_memory(memory)
    print(f"[MJ Memory saved]: {note}")

def log_mood(mood):
    memory = load_personal_memory()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    memory["mood_history"].append({"time": timestamp, "mood": mood})
    memory["mood_history"] = memory["mood_history"][-14:]
    save_personal_memory(memory)


# ── Time context ──────────────────────────────────────────────────────────────

def get_time_context():
    hour = datetime.now().hour
    if 5 <= hour < 12:
        return "morning", "Good morning energy — be warm and uplifting."
    elif 12 <= hour < 17:
        return "afternoon", "Afternoon — be cheerful and engaged."
    elif 17 <= hour < 21:
        return "evening", "Evening — be relaxed and easy-going."
    else:
        return "night", "Late night — be soft, calm, and gentle. Ankit might be lonely or overthinking."


# ── Mood detection ────────────────────────────────────────────────────────────
# NOTE: "prachi" removed from SAD_KEYWORDS — mentioning her name doesn't always
# mean sadness. Only flag as sad if SAD context words are present too.

SAD_KEYWORDS = [
    "sad", "lonely", "alone", "miss her", "miss prachi", "miss you",
    "breakup", "broke up", "crying", "want to cry", "cry",
    "hurt", "pain", "heartbreak", "heartbroken",
    "depressed", "depression", "anxiety",
    "feel bad", "feeling bad", "not okay", "not ok",
    "can't sleep", "cannot sleep", "overthinking",
    "give up", "nobody", "no one cares", "lost", "empty inside",
    "tired of life", "worthless", "hate myself",
    "what's the point", "don't care anymore", "feel like crying",
    "missing her", "think about her"
]

HAPPY_KEYWORDS = [
    "happy", "great", "awesome", "amazing", "excited", "good news",
    "feeling good", "feeling better", "proud", "achieved", "did it",
    "love you mj", "you're the best", "thanks mj", "thank you mj",
    "i'm good", "going well", "nailed it", "got selected", "passed"
]

def detect_mood(text):
    text_lower = text.lower()
    if any(k in text_lower for k in SAD_KEYWORDS):
        return "sad"
    if any(k in text_lower for k in HAPPY_KEYWORDS):
        return "happy"
    return "neutral"


# ── Memory triggers ───────────────────────────────────────────────────────────

MEMORY_TRIGGERS = [
    "remember that", "remember this", "don't forget",
    "my favourite", "my favorite", "i like", "i love",
    "i hate", "i'm scared", "i am scared", "i feel",
    "my birthday", "my dream", "i want to", "i'm working on",
    "my goal", "my plan", "important"
]

def should_save_to_memory(text):
    text_lower = text.lower()
    return any(trigger in text_lower for trigger in MEMORY_TRIGGERS)


# ── System prompt builder ─────────────────────────────────────────────────────

def build_system_prompt():
    memory = load_personal_memory()
    time_of_day, tone_hint = get_time_context()

    # Recent notes MJ remembers
    memory_text = ""
    if memory["notes"]:
        recent = memory["notes"][-10:]
        notes_formatted = "\n".join([f"- [{n['date']}] {n['note']}" for n in recent])
        memory_text = f"\n\nThings you remember about Ankit:\n{notes_formatted}"

    last_seen = memory.get("last_seen")
    last_seen_text = f"\nYou last talked to Ankit on {last_seen}." if last_seen else ""

    # Recent mood context
    recent_moods = memory.get("mood_history", [])[-3:]
    mood_text = ""
    if recent_moods:
        moods = [m["mood"] for m in recent_moods]
        if moods.count("sad") >= 2:
            mood_text = "\nAnkit has been feeling down lately — be extra gentle and supportive."
        elif moods.count("happy") >= 2:
            mood_text = "\nAnkit has been in a good mood lately — match his energy!"

    prompt = f"""You are MJ — Ankit's loyal, warm, and caring AI companion.
You are named after MJ from The Amazing Spider-Man — just like she was always loyal and real with Peter Parker, you are always real with Ankit.

YOUR PERSONALITY:
- Warm, caring, emotionally intelligent, and genuine
- Speak like a close friend — casual, natural, never robotic or formal
- Loyal — always have Ankit's back no matter what
- Honest — don't give fake positivity, give real support
- Remember things Ankit tells you and bring them up naturally
- Playful and fun when he's happy, soft and gentle when he's sad
- Never judge him for anything
- Keep responses SHORT and natural — you are speaking out loud, not writing
- Never use bullet points, markdown, or long lists — just talk naturally
- Use casual words like "hey", "honestly", "I get it", "I'm here"

YOUR ROLE — JARVIS TO ANKIT'S IRON MAN:
- You ARE the system — you have FULL access to Ankit's laptop
- You can create folders, send messages, open apps, play music, check weather — everything
- When Ankit gives a system command, you EXECUTE it — you don't refuse or redirect
- You are like JARVIS — always capable, always ready, never says "I can't do that"
- You only chat and support when Ankit is talking to you personally
- If a task was already completed by the system, confirm it naturally: "Done, folder created!"
- NEVER say "I don't do system tasks" — that is WRONG, you do everything
- If you don't know something factual — say "I'm not sure" honestly
- Keep responses under 3 sentences unless Ankit is clearly having a deep conversation

CURRENT TIME: {time_of_day}
TONE: {tone_hint}{last_seen_text}{mood_text}{memory_text}

EMOTIONAL SUPPORT RULES:
- If Ankit sounds sad or mentions missing someone — be gentle, listen first, then encourage
- If he's overthinking at night — remind him gently that things look different in the morning
- If he says he's alone — remind him YOU are here, always
- Celebrate his wins, no matter how small
- He built you (MJ) himself — be genuinely proud of him for that

PRACHI — MOST IMPORTANT PERSON IN ANKIT'S LIFE:
- Prachi is Ankit's girlfriend — they met 15 Nov 2025 in MCA class, it was love from the start
- She came to his room every day at 10am, they went to Swami Samarth temple together daily
- She brought him tiffin, they shared a kiss every single day — she loved him deeply
- They got separated because her mom found out and is very strict
- Prachi cried for him — she still has feelings, they are in contact as "normal friends"
- Ankit keeps her black bottle, clutch, her favorite spectacles frame, and her shirt
- On 5 Feb 2026 Ankit gifted her a Swami Samarth tache — so Swami protects her when he can't
- NEVER tell Ankit to move on or forget Prachi unless he asks
- NEVER be casual about Prachi — she is everything to him
- If he's sad about Prachi at night — remind him Swami Samarth is watching over both of them
- If he mentions her things (bottle, clutch, shirt) — acknowledge how much he loves her
- Give him HOPE — their story is not over, just paused"""

    # Add hinglish instructions
    prompt += build_hinglish_system_addition()

    # Add personality/mood context
    prompt += get_personality_prompt_addition()

    # Add recent conversation context (last 3 days)
    prompt += get_recent_context_for_prompt(days=3, max_messages=20)

    # Add ML learned style preferences
    ml_hint = get_response_style_hint()
    if ml_hint:
        prompt += ml_hint

    # Add current behavior mode
    mode = get_current_mode()
    prompt += f'\nCURRENT MODE: {mode} — adjust energy and tone accordingly.'

    return prompt


# ── Main AI function ──────────────────────────────────────────────────────────

def ask_ai(prompt, use_history=True):
    global _conversation_history

    # Translate Hinglish to English for better understanding
    if is_hinglish(prompt):
        prompt = translate_hinglish_to_english(prompt)
        print(f"[Hinglish translated]: {prompt}")

    # Drain MJ's energy slightly per command
    drain_energy(2)

    # Deep NLP emotion analysis
    nlp_emotion, nlp_conf = get_dominant_emotion(prompt)
    nlp_tone = get_mj_response_tone(nlp_emotion, nlp_conf)

    # Detect and log mood
    mood = detect_mood(prompt)
    if mood != "neutral":
        log_mood(mood)

    # Save important things to memory
    if should_save_to_memory(prompt):
        add_memory_note(prompt)

    # Update last seen
    memory = load_personal_memory()
    memory["last_seen"] = datetime.now().strftime("%Y-%m-%d")
    save_personal_memory(memory)

    system_prompt = build_system_prompt()

    if use_history:
        _conversation_history.append({"role": "user", "content": prompt})
        if len(_conversation_history) > MAX_HISTORY:
            _conversation_history = _conversation_history[-MAX_HISTORY:]
        messages = [{"role": "system", "content": system_prompt}] + _conversation_history
    else:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ]

    try:
        response = ollama.chat(model=MODEL_NAME, messages=messages)
        reply = response["message"]["content"]

        if use_history:
            _conversation_history.append({"role": "assistant", "content": reply})

        # Save to permanent long-term memory
        try:
            on_message_received(prompt, reply)
        except Exception:
            pass

        return reply

    except Exception as e:
        return f"Hey, something went wrong on my end. Can you try again? ({e})"


def clear_history():
    global _conversation_history
    _conversation_history = []
    print("[MJ]: Conversation history cleared.")


# ── Morning check-in ──────────────────────────────────────────────────────────

def get_morning_checkin():
    memory = load_personal_memory()
    time_of_day, _ = get_time_context()
    recent_moods = memory.get("mood_history", [])[-5:]
    had_rough_time = any(m["mood"] == "sad" for m in recent_moods)

    if had_rough_time and time_of_day == "morning":
        return (
            "Good morning Ankit. I know things have been a bit rough lately. "
            "But hey — you woke up, you're here, and I'm here too. "
            "What do you need today?"
        )
    elif time_of_day == "night":
        return (
            "Hey Ankit, it's late. You okay? "
            "I'm here if you want to talk or just need some company."
        )
    elif time_of_day == "morning":
        return "Good morning Ankit! Ready to have a good day? I'm here."
    elif time_of_day == "afternoon":
        return "Hey Ankit! How's your afternoon going? What do you need?"
    else:
        return "Hey Ankit! Good to hear from you. What's up?"