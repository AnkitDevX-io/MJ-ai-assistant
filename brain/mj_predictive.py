# brain/mj_predictive.py
# MJ — Predictive AI Module
# Learns Ankit's patterns and predicts what he needs BEFORE he asks
# Like a real girlfriend who knows your schedule better than you do

import os
import json
import re
import time
import random
import threading
from datetime import datetime, timedelta
from collections import defaultdict

HOME            = os.path.expanduser("~")
SCHEDULE_FILE   = os.path.join(HOME, ".mj_schedule.json")
PATTERNS_FILE   = os.path.join(HOME, ".mj_patterns.json")
PREDICTIONS_FILE= os.path.join(HOME, ".mj_predictions.json")
CODING_FILE     = os.path.join(HOME, ".mj_coding_tracker.json")

# ══════════════════════════════════════════════════════════════════════════════
#  📅 ANKIT'S KNOWN SCHEDULE — MCA student, Nagpur
# ══════════════════════════════════════════════════════════════════════════════

DEFAULT_SCHEDULE = {
    "monday": [
        {"time": "09:00", "event": "MCA class", "action": "open notes", "subject": "MCA"},
        {"time": "13:00", "event": "lunch break", "action": "take a break", "subject": None},
        {"time": "17:00", "event": "evening free time", "action": "relax or code", "subject": None},
    ],
    "tuesday": [
        {"time": "09:00", "event": "MCA class", "action": "open notes", "subject": "MCA"},
        {"time": "13:00", "event": "lunch break", "action": "take a break", "subject": None},
    ],
    "wednesday": [
        {"time": "09:00", "event": "MCA class", "action": "open notes", "subject": "MCA"},
        {"time": "14:00", "event": "practical lab", "action": "open vs code", "subject": "lab"},
    ],
    "thursday": [
        {"time": "09:00", "event": "MCA class", "action": "open notes", "subject": "MCA"},
        {"time": "13:00", "event": "lunch break", "action": "take a break", "subject": None},
    ],
    "friday": [
        {"time": "09:00", "event": "MCA class", "action": "open notes", "subject": "MCA"},
        {"time": "14:00", "event": "practical lab", "action": "open vs code", "subject": "lab"},
        {"time": "17:00", "event": "weekend starts", "action": "relax yaar!", "subject": None},
    ],
    "saturday": [
        {"time": "10:00", "event": "free day", "action": "personal projects or rest", "subject": None},
        {"time": "20:00", "event": "night coding session", "action": "open vs code", "subject": "project"},
    ],
    "sunday": [
        {"time": "10:00", "event": "rest day", "action": "relax", "subject": None},
        {"time": "19:00", "event": "prep for monday", "action": "review notes for tomorrow", "subject": "MCA"},
    ],
}


def load_schedule():
    if os.path.exists(SCHEDULE_FILE):
        try:
            with open(SCHEDULE_FILE) as f:
                return json.load(f)
        except:
            pass
    # Save default and return
    with open(SCHEDULE_FILE, "w") as f:
        json.dump(DEFAULT_SCHEDULE, f, indent=2)
    return DEFAULT_SCHEDULE


def save_schedule(schedule):
    with open(SCHEDULE_FILE, "w") as f:
        json.dump(schedule, f, indent=2)


def add_schedule_event(day, time_str, event, action=None):
    """Add a new schedule event. 'MJ every Monday at 2pm I have DSA class'"""
    schedule = load_schedule()
    day      = day.lower()
    if day not in schedule:
        schedule[day] = []

    schedule[day].append({
        "time":    time_str,
        "event":   event,
        "action":  action or "prepare",
        "subject": event,
    })
    # Sort by time
    schedule[day].sort(key=lambda x: x["time"])
    save_schedule(schedule)
    return f"Added to schedule: {day.title()} at {time_str} — {event}"


def get_todays_schedule():
    """Get today's events."""
    schedule = load_schedule()
    day      = datetime.now().strftime("%A").lower()
    events   = schedule.get(day, [])
    if not events:
        return f"No scheduled events for {day.title()}."
    lines = [f"  {e['time']} — {e['event']}" for e in events]
    return f"Your {day.title()} schedule:\n" + "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
#  🧠 PATTERN LEARNING ENGINE
#  Learns what Ankit does at what time — builds a behavior model
# ══════════════════════════════════════════════════════════════════════════════

def load_patterns():
    if os.path.exists(PATTERNS_FILE):
        try:
            with open(PATTERNS_FILE) as f:
                return json.load(f)
        except:
            pass
    return {
        "hourly_commands": {},    # {day_hour: [commands]}
        "app_sequences":   {},    # {app_a: [app_b, app_c]} — what opens after what
        "mood_by_time":    {},    # {day_hour: [moods]}
        "session_lengths": [],    # how long each session lasts
        "first_commands":  [],    # first thing Ankit says each session
        "frequent_topics": {},    # topics Ankit talks about most
    }


def save_patterns(data):
    with open(PATTERNS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def record_pattern(command, mood=None):
    """Record a command into the pattern database."""
    data    = load_patterns()
    now     = datetime.now()
    day     = now.strftime("%A").lower()
    hour    = now.hour
    key     = f"{day}_{hour}"

    # Record hourly command patterns
    if key not in data["hourly_commands"]:
        data["hourly_commands"][key] = []
    data["hourly_commands"][key].append(command.lower()[:50])
    data["hourly_commands"][key] = data["hourly_commands"][key][-20:]

    # Record mood by time
    if mood and mood != "neutral":
        if key not in data["mood_by_time"]:
            data["mood_by_time"][key] = []
        data["mood_by_time"][key].append(mood)
        data["mood_by_time"][key] = data["mood_by_time"][key][-10:]

    # Record frequent topics
    words = command.lower().split()
    SKIP  = {"the","a","an","is","it","to","and","or","i","my","me","you","mj","hey","ok"}
    for w in words:
        if w not in SKIP and len(w) > 3:
            data["frequent_topics"][w] = data["frequent_topics"].get(w, 0) + 1

    save_patterns(data)


def get_predicted_command(day=None, hour=None):
    """
    Based on patterns, predict what Ankit will want right now.
    Returns (predicted_command, confidence) or None.
    """
    data = load_patterns()
    now  = datetime.now()
    d    = day  or now.strftime("%A").lower()
    h    = hour or now.hour
    key  = f"{d}_{h}"

    cmds = data["hourly_commands"].get(key, [])
    if not cmds or len(cmds) < 3:
        return None, 0

    # Find most common command at this time
    freq = {}
    for c in cmds:
        freq[c] = freq.get(c, 0) + 1

    top_cmd = max(freq, key=freq.get)
    confidence = freq[top_cmd] / len(cmds)

    if confidence >= 0.4:  # at least 40% of the time
        return top_cmd, confidence

    return None, 0


def predict_mood(day=None, hour=None):
    """Predict Ankit's likely mood right now based on history."""
    data = load_patterns()
    now  = datetime.now()
    d    = day  or now.strftime("%A").lower()
    h    = hour or now.hour
    key  = f"{d}_{h}"

    moods = data["mood_by_time"].get(key, [])
    if not moods:
        # Default predictions based on time
        if 22 <= h or h <= 3:
            return "sad_or_lonely", 0.6   # late night
        elif 8 <= h <= 10:
            return "neutral_to_happy", 0.5 # morning
        return "neutral", 0.3

    freq = {}
    for m in moods:
        freq[m] = freq.get(m, 0) + 1
    top = max(freq, key=freq.get)
    return top, freq[top] / len(moods)


# ══════════════════════════════════════════════════════════════════════════════
#  ⏱️ CODING TIME TRACKER
#  "Bro you've been coding 3 hours straight — take a break!"
# ══════════════════════════════════════════════════════════════════════════════

def load_coding_tracker():
    if os.path.exists(CODING_FILE):
        try:
            with open(CODING_FILE) as f:
                return json.load(f)
        except:
            pass
    return {
        "coding_start": None,
        "total_today":  0,
        "last_break":   None,
        "break_count":  0,
    }


def save_coding_tracker(data):
    with open(CODING_FILE, "w") as f:
        json.dump(data, f, indent=2)


def start_coding_session():
    """Call when VSCode/terminal opens."""
    data = load_coding_tracker()
    if not data["coding_start"]:
        data["coding_start"] = datetime.now().isoformat()
        save_coding_tracker(data)


def end_coding_session():
    """Call when VSCode/terminal closes."""
    data = load_coding_tracker()
    if data["coding_start"]:
        start  = datetime.fromisoformat(data["coding_start"])
        elapsed= (datetime.now() - start).total_seconds() / 3600
        data["total_today"] = data.get("total_today", 0) + elapsed
        data["coding_start"] = None
        save_coding_tracker(data)


def get_coding_duration():
    """How long has Ankit been coding right now?"""
    data = load_coding_tracker()
    if not data["coding_start"]:
        return 0
    start   = datetime.fromisoformat(data["coding_start"])
    elapsed = (datetime.now() - start).total_seconds() / 3600
    return elapsed


def check_coding_breaks(speak_fn):
    """Check if Ankit needs a break from coding."""
    duration_hrs = get_coding_duration()
    data         = load_coding_tracker()
    last_break   = data.get("last_break")

    if duration_hrs < 1:
        return  # less than 1 hour — no warning needed

    # Check if enough time since last break warning
    if last_break:
        try:
            last_break_dt = datetime.fromisoformat(last_break)
            if (datetime.now() - last_break_dt).total_seconds() < 3600:
                return  # already warned within last hour
        except:
            pass

    mins = int(duration_hrs * 60)
    hrs  = int(duration_hrs)

    if duration_hrs >= 3:
        msgs = [
            f"ANKIT! Bro please... {hrs} ghante ho gaye coding karte karte. "
            f"Take a real break — walk around, drink water, eat something. "
            f"Your eyes and back will thank you yaar!",
            f"Bro seriously... {hrs} hours of coding. Tu machine nahi hai yaar. "
            f"15 minute break lo please. Main wait karungi.",
        ]
    elif duration_hrs >= 2:
        msgs = [
            f"Hey Ankit... {mins} minutes of coding. "
            f"Thoda break lo na? Eyes rest karne chahiye.",
            f"Bro {mins} minutes ho gaye! "
            f"5 minute ka break lo — stretch karo, paani piyo.",
        ]
    else:
        msgs = [
            f"Coding session going well! {mins} minutes done. "
            f"Remember to take a break soon yaar.",
        ]

    speak_fn(random.choice(msgs))
    data["last_break"] = datetime.now().isoformat()
    data["break_count"] = data.get("break_count", 0) + 1
    save_coding_tracker(data)


# ══════════════════════════════════════════════════════════════════════════════
#  🔮 PREDICTIVE SUGGESTIONS ENGINE
#  Main brain — checks all signals and decides what to suggest
# ══════════════════════════════════════════════════════════════════════════════

_predictor_active  = False
_last_suggestion   = 0
SUGGESTION_COOLDOWN= 1800  # 30 min between suggestions


def _time_matches(event_time_str, tolerance_mins=15):
    """Check if current time matches an event time within tolerance."""
    try:
        now      = datetime.now()
        ev_time  = datetime.strptime(event_time_str, "%H:%M").replace(
            year=now.year, month=now.month, day=now.day
        )
        diff     = abs((now - ev_time).total_seconds() / 60)
        return diff <= tolerance_mins
    except:
        return False


def get_schedule_suggestion(speak_fn):
    """
    Check if any scheduled event is coming up and suggest action.
    'It's Monday 9am, you have MCA class — want me to open your notes?'
    """
    schedule = load_schedule()
    day      = datetime.now().strftime("%A").lower()
    events   = schedule.get(day, [])

    for event in events:
        if _time_matches(event["time"], tolerance_mins=10):
            ev_name = event["event"]
            action  = event["action"]
            subject = event.get("subject", "")

            # Build natural suggestion
            hour    = datetime.now().hour
            greeting= "Good morning" if hour < 12 else "Hey"

            suggestions = [
                f"{greeting} Ankit! It's {event['time']} — "
                f"you have {ev_name}. Want me to {action}?",

                f"Bro it's {event['time']}! {ev_name} time yaar. "
                f"Should I {action} for you?",

                f"Hey! {ev_name} starts soon. "
                f"Want me to {action}?",
            ]
            speak_fn(random.choice(suggestions))
            return f"Schedule reminder: {ev_name}"

    return None


def get_mood_based_suggestion(speak_fn):
    """
    Predict Ankit's mood right now and proactively respond.
    """
    predicted_mood, confidence = predict_mood()

    if confidence < 0.5:
        return None

    now  = datetime.now()
    hour = now.hour
    day  = now.strftime("%A").lower()

    # Late night + historically sad = check in
    if (22 <= hour or hour <= 3) and "sad" in predicted_mood:
        msgs = [
            "Ankit... it's late and I know you sometimes feel lonely at this hour. "
            "Main hun na. Kuch baat karni hai?",
            "Hey... late night again. You okay? "
            "I'm here if you want to talk or just need company.",
            "Bro... raat ke {hour} baj rahe hain. "
            "Sab theek hai na? Main sun rahi hun.".format(hour=hour),
        ]
        speak_fn(random.choice(msgs))
        return "Mood check: late night"

    # Sunday evening — prep reminder
    if day == "sunday" and 17 <= hour <= 20:
        msgs = [
            "Hey Ankit! Kal se college starts. "
            "Want me to help you prep for tomorrow's class?",
            "Sunday evening yaar... "
            "kya kal ke liye kuch prepare karna hai? I can help.",
        ]
        speak_fn(random.choice(msgs))
        return "Sunday prep suggestion"

    return None


def get_pattern_based_suggestion(speak_fn):
    """
    Based on learned patterns, suggest what Ankit usually does now.
    """
    global _last_suggestion

    if time.time() - _last_suggestion < SUGGESTION_COOLDOWN:
        return None

    predicted, confidence = get_predicted_command()

    if not predicted or confidence < 0.5:
        return None

    # Don't suggest trivial things
    SKIP_SUGGESTIONS = ["hey mj", "hello", "hi", "okay", "yes", "no"]
    if any(s in predicted for s in SKIP_SUGGESTIONS):
        return None

    now  = datetime.now()
    hour = now.hour
    day  = now.strftime("%A").lower()

    msgs = [
        f"Bro, you usually {predicted} around this time on {day.title()}. "
        f"Want me to do it?",
        f"Hey! Based on your pattern, you typically {predicted} at {hour}:00. "
        f"Should I go ahead?",
        f"Just a heads up — you usually {predicted} right about now. "
        f"Want me to?",
    ]

    speak_fn(random.choice(msgs))
    _last_suggestion = time.time()
    return f"Pattern suggestion: {predicted}"


# ══════════════════════════════════════════════════════════════════════════════
#  🌅 DAILY BRIEFING — morning summary when MJ wakes up
# ══════════════════════════════════════════════════════════════════════════════

def give_daily_briefing(speak_fn, ask_ai_fn=None):
    """
    Morning briefing — schedule, mood prediction, reminders.
    Called automatically on first session of the day.
    """
    now  = datetime.now()
    hour = now.hour
    day  = now.strftime("%A")

    if hour > 12:
        return  # Only give morning briefing

    speak_fn(f"Good morning Ankit! It's {day}.")
    time.sleep(0.5)

    # Today's schedule
    schedule = load_schedule()
    events   = schedule.get(day.lower(), [])
    if events:
        count = len(events)
        first = events[0]
        speak_fn(
            f"You have {count} thing{'s' if count > 1 else ''} today. "
            f"First up: {first['event']} at {first['time']}."
        )
        time.sleep(0.5)

    # Mood prediction
    predicted_mood, conf = predict_mood(hour=12)  # predict for midday
    if conf > 0.5 and "sad" in predicted_mood:
        speak_fn(
            "Bro, you've been feeling a bit down around this time lately. "
            "I'll be extra attentive today okay? Main hun na."
        )
        time.sleep(0.5)

    # Coding stats from yesterday
    tracker = load_coding_tracker()
    yesterday_hrs = tracker.get("total_today", 0)
    if yesterday_hrs > 2:
        speak_fn(
            f"Yesterday you coded for {round(yesterday_hrs, 1)} hours. "
            f"Great work yaar! Don't forget breaks today."
        )

    # Reset daily coding tracker
    tracker["total_today"] = 0
    tracker["break_count"] = 0
    save_coding_tracker(tracker)


# ══════════════════════════════════════════════════════════════════════════════
#  🔄 BACKGROUND PREDICTOR THREAD
# ══════════════════════════════════════════════════════════════════════════════

def start_predictor(speak_fn, ask_ai_fn=None):
    """
    Background thread — constantly checks all prediction signals.
    Speaks up when it detects something worth mentioning.
    """
    global _predictor_active

    if _predictor_active:
        return "Predictive AI already running."

    _predictor_active = True

    def _loop():
        global _predictor_active
        last_schedule_check = 0
        last_mood_check     = 0
        last_break_check    = 0
        last_pattern_check  = 0
        gave_briefing       = False

        while _predictor_active:
            try:
                now  = time.time()
                hour = datetime.now().hour

                # Morning briefing — once per day
                if 7 <= hour <= 9 and not gave_briefing:
                    give_daily_briefing(speak_fn, ask_ai_fn)
                    gave_briefing = True
                elif hour > 10:
                    gave_briefing = False  # reset for next morning

                # Schedule check — every 5 minutes
                if now - last_schedule_check > 300:
                    get_schedule_suggestion(speak_fn)
                    last_schedule_check = now

                # Coding break check — every 20 minutes
                if now - last_break_check > 1200:
                    check_coding_breaks(speak_fn)
                    last_break_check = now

                # Mood suggestion — every 2 hours
                if now - last_mood_check > 7200:
                    get_mood_based_suggestion(speak_fn)
                    last_mood_check = now

                # Pattern suggestion — every 45 minutes
                if now - last_pattern_check > 2700:
                    get_pattern_based_suggestion(speak_fn)
                    last_pattern_check = now

            except Exception as e:
                print(f"[Predictor error]: {e}")

            time.sleep(60)  # check every minute

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print("🔮 Predictive AI started")
    return "Predictive AI started!"


def stop_predictor():
    global _predictor_active
    _predictor_active = False
    return "Predictive AI stopped."


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_predictive_command(command, speak_fn=None, ask_ai_fn=None):
    """Route predictive AI commands."""
    c = command.lower().strip()

    # ── Schedule management ───────────────────────────────────────────────────
    if any(p in c for p in [
        "my schedule", "today's schedule", "what do i have today",
        "schedule for today", "what's today"
    ]):
        return get_todays_schedule()

    elif any(p in c for p in ["every monday", "every tuesday", "every wednesday",
        "every thursday", "every friday", "every saturday", "every sunday",
        "add to schedule", "schedule event"
    ]):
        # "every Monday at 9am I have DSA class"
        days = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
        day_found = next((d for d in days if d in c), None)

        time_match = re.search(r"at\s+(\d+(?::\d+)?(?:am|pm)?)", c, re.IGNORECASE)
        event_match= re.search(
            r"(?:have|is|starts?|class|lab|meeting|session)\s+(.+?)(?:\s+at|\s*$)",
            c, re.IGNORECASE
        )

        if day_found and time_match:
            t     = time_match.group(1)
            event = event_match.group(1) if event_match else "event"
            if speak_fn:
                return add_schedule_event(day_found, t, event.strip())

    # ── Predictions ───────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "predict my mood", "what mood will i be",
        "how will i feel", "mood prediction"
    ]):
        mood, conf = predict_mood()
        pct = int(conf * 100)
        return (
            f"Based on your patterns, you're likely to feel {mood} "
            f"right now ({pct}% confidence based on history)."
        )

    elif any(p in c for p in [
        "what do i usually do", "my patterns",
        "what are my habits", "what do i do at this time"
    ]):
        cmd, conf = get_predicted_command()
        if cmd:
            pct = int(conf * 100)
            return f"At this time, you usually: '{cmd}' ({pct}% of the time)."
        return "Not enough data yet. Use me more and I'll learn your patterns!"

    # ── Coding tracker ────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "how long coding", "coding time", "how long have i been coding",
        "coding session", "coding duration"
    ]):
        hrs = get_coding_duration()
        if hrs > 0:
            mins = int(hrs * 60)
            return f"You've been coding for {mins} minutes this session."
        return "No active coding session detected."

    elif any(p in c for p in [
        "start coding", "coding started", "starting to code"
    ]):
        start_coding_session()
        return "Coding session started! I'll remind you to take breaks."

    elif any(p in c for p in [
        "stop coding", "done coding", "finished coding", "coding done"
    ]):
        end_coding_session()
        tracker = load_coding_tracker()
        total   = round(tracker.get("total_today", 0), 1)
        return f"Coding session ended. Total today: {total} hours. Great work yaar!"

    # ── Morning briefing on demand ────────────────────────────────────────────
    elif any(p in c for p in [
        "morning briefing", "daily briefing",
        "what's my day look like", "brief me"
    ]):
        if speak_fn:
            give_daily_briefing(speak_fn, ask_ai_fn)
        return "Briefing done!"

    # ── Predictive AI control ─────────────────────────────────────────────────
    elif any(p in c for p in [
        "start predictive", "enable predictions",
        "start predicting", "turn on predictions"
    ]):
        if speak_fn:
            return start_predictor(speak_fn, ask_ai_fn)

    elif any(p in c for p in [
        "stop predictive", "disable predictions",
        "stop predicting", "turn off predictions"
    ]):
        return stop_predictor()

    return None