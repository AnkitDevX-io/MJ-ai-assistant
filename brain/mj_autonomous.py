# brain/mj_autonomous.py
# MJ — Self Decision Making Module
# Acts without permission based on situation
# PROTECTED: Ollama, Python, VS Code, MJ itself — NEVER killed

import os
import re
import json
import time
import random
import threading
import subprocess
from datetime import datetime, timedelta

HOME       = os.path.expanduser("~")
STATE_FILE = os.path.join(HOME, ".mj_autonomous_state.json")

# ══════════════════════════════════════════════════════════════════════════════
#  🛡️  PROTECTED PROCESSES — NEVER KILL THESE
# ══════════════════════════════════════════════════════════════════════════════

PROTECTED_PROCESSES = [
    # AI & MJ core
    "ollama", "ollama_llama_server", "ollama serve",
    "python", "python3", "main.py", "ai_friend",
    # Development tools
    "code", "vscode", "code-server",
    "node", "npm", "yarn",
    "git", "gcc", "g++", "javac", "java",
    "jupyter", "ipython",
    # System critical
    "systemd", "init", "kernel", "kworker",
    "Xorg", "wayland", "weston",
    "pipewire", "pulseaudio", "alsa",
    "NetworkManager", "wpa_supplicant",
    "dbus", "avahi", "polkit",
    # Terminal
    "bash", "zsh", "fish", "sh",
    "gnome-terminal", "konsole", "xterm",
]

def is_protected(process_name, cmdline=""):
    """Check if a process should never be killed."""
    pname = process_name.lower()
    cmd   = cmdline.lower()
    for p in PROTECTED_PROCESSES:
        if p.lower() in pname or p.lower() in cmd:
            return True
    return False


def get_killable_heavy_processes(cpu_threshold=60, mem_threshold=500):
    """
    Get heavy processes that are safe to kill.
    Returns list of (pid, name, cpu%, mem_mb) — EXCLUDING protected ones.
    """
    killable = []
    try:
        result = subprocess.run(
            ["ps", "aux", "--sort=-%cpu"],
            capture_output=True, text=True
        )
        for line in result.stdout.split("\n")[1:20]:
            parts = line.split()
            if len(parts) < 11:
                continue
            try:
                pid   = int(parts[1])
                cpu   = float(parts[2])
                mem   = float(parts[3])
                name  = parts[10]
                cmd   = " ".join(parts[10:])

                if cpu < cpu_threshold and mem < mem_threshold:
                    continue
                if is_protected(name, cmd):
                    continue
                # Skip system processes
                if pid < 100:
                    continue

                killable.append((pid, name, cpu, mem))
            except (ValueError, IndexError):
                continue
    except Exception as e:
        print(f"[Autonomous]: Process scan error: {e}")

    return killable[:5]  # max 5 at a time


# ══════════════════════════════════════════════════════════════════════════════
#  🌡️  TEMPERATURE DECISIONS
# ══════════════════════════════════════════════════════════════════════════════

_last_temp_action  = 0
_temp_warned       = False

def handle_high_temperature(temp, speak_fn):
    """Auto-decisions when laptop is getting hot."""
    global _last_temp_action, _temp_warned

    now = time.time()
    if now - _last_temp_action < 300:  # 5 min cooldown
        return

    _last_temp_action = now

    if temp >= 95:
        # CRITICAL — act immediately without asking
        speak_fn(
            f"Ankit! Laptop is at {temp} degrees — that's critical! "
            f"I'm killing heavy processes to protect your hardware right now."
        )
        killable = get_killable_heavy_processes(cpu_threshold=40)
        killed   = []

        for pid, name, cpu, mem in killable:
            try:
                subprocess.run(["kill", "-9", str(pid)], capture_output=True)
                killed.append(name)
                print(f"[Autonomous]: Killed {name} (PID {pid}) — {cpu}% CPU")
            except Exception:
                pass

        if killed:
            speak_fn(f"Closed {', '.join(killed[:3])} to cool down. Ollama and VS Code are safe.")
        else:
            speak_fn("No killable processes found. Please close some apps manually.")

    elif temp >= 85:
        # HIGH — warn + suggest
        if not _temp_warned:
            _temp_warned = True
            msgs = [
                f"Hey Ankit, laptop is at {temp} degrees. Should I close some heavy apps?",
                f"Ankit, {temp} degrees is getting hot. Want me to reduce the load?",
            ]
            speak_fn(random.choice(msgs))

            # Auto-reduce CPU by lowering screen brightness
            subprocess.run(
                ["brightnessctl", "set", "50%"],
                capture_output=True
            )
            print("[Autonomous]: Dimmed screen to reduce heat")

    elif temp < 75:
        _temp_warned = False  # reset warning


# ══════════════════════════════════════════════════════════════════════════════
#  🍽️  MEAL & HEALTH DECISIONS
# ══════════════════════════════════════════════════════════════════════════════

def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE) as f:
                return json.load(f)
        except:
            pass
    return {
        "last_meal_time":      None,
        "last_water_time":     None,
        "last_stretch_time":   None,
        "last_sleep_reminder": None,
        "last_break_time":     None,
        "session_start":       datetime.now().isoformat(),
        "meals_today":         0,
        "water_count":         0,
    }


def save_state(state):
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)


def check_meal_reminder(speak_fn):
    """Remind Ankit to eat if he hasn't for too long."""
    state = load_state()
    now   = datetime.now()

    last = state.get("last_meal_time")
    if last:
        try:
            last_dt   = datetime.fromisoformat(last)
            hours_ago = (now - last_dt).total_seconds() / 3600
        except:
            hours_ago = 7  # assume long time
    else:
        hours_ago = 7  # first run

    # Remind after 5 hours of no food
    if hours_ago >= 5:
        hour = now.hour
        if 7 <= hour <= 10:
            meal = "breakfast"
        elif 12 <= hour <= 14:
            meal = "lunch"
        elif 19 <= hour <= 21:
            meal = "dinner"
        else:
            meal = "something"

        msgs = [
            f"Ankit... have you eaten? It's been {int(hours_ago)} hours. Please have {meal}.",
            f"Hey! Don't forget to eat yaar. You've been working for {int(hours_ago)} hours.",
            f"Ankit, {meal} time! You can't code well on an empty stomach. Take a break.",
        ]
        speak_fn(random.choice(msgs))


def log_meal(speak_fn=None):
    """Called when Ankit says he ate something."""
    state = load_state()
    state["last_meal_time"] = datetime.now().isoformat()
    state["meals_today"]    = state.get("meals_today", 0) + 1
    save_state(state)
    if speak_fn:
        speak_fn("Good! Logged your meal. Eat well yaar!")
    return "Meal logged!"


def check_water_reminder(speak_fn):
    """Remind to drink water every 90 minutes."""
    state = load_state()
    last  = state.get("last_water_time")
    now   = datetime.now()

    if last:
        try:
            mins_ago = (now - datetime.fromisoformat(last)).total_seconds() / 60
        except:
            mins_ago = 100
    else:
        mins_ago = 100

    if mins_ago >= 90:
        msgs = [
            "Ankit! Drink some water. Seriously, stay hydrated yaar.",
            "Hey, when did you last drink water? Go get a glass right now!",
            "Water break! Your brain needs it to code well.",
        ]
        speak_fn(random.choice(msgs))
        state["last_water_time"] = now.isoformat()
        save_state(state)


def log_water(speak_fn=None):
    """Log water intake."""
    state = load_state()
    state["last_water_time"] = datetime.now().isoformat()
    state["water_count"]     = state.get("water_count", 0) + 1
    save_state(state)
    count = state["water_count"]
    msg   = f"Good! That's {count} glass{'es' if count > 1 else ''} today. Stay hydrated!"
    if speak_fn:
        speak_fn(msg)
    return msg


# ══════════════════════════════════════════════════════════════════════════════
#  📅  DEADLINE & SCHEDULE DECISIONS
# ══════════════════════════════════════════════════════════════════════════════

DEADLINES_FILE = os.path.join(HOME, ".mj_deadlines.json")


def load_deadlines():
    if os.path.exists(DEADLINES_FILE):
        try:
            with open(DEADLINES_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"deadlines": []}


def save_deadlines(data):
    with open(DEADLINES_FILE, 'w') as f:
        json.dump(data, f, indent=2)


def add_deadline(task, due_date_str, speak_fn=None):
    """Add a deadline MJ will track."""
    data = load_deadlines()
    data["deadlines"].append({
        "task":     task,
        "due":      due_date_str,
        "reminded": False,
        "done":     False,
    })
    save_deadlines(data)
    msg = f"Deadline added: {task} due {due_date_str}. I'll remind you!"
    if speak_fn:
        speak_fn(msg)
    return msg


def check_deadlines(speak_fn, ask_ai_fn=None):
    """
    Auto-act on upcoming deadlines.
    Tomorrow's deadline → opens related notes/files automatically.
    """
    data      = load_deadlines()
    now       = datetime.now()
    tomorrow  = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    today_str = now.strftime("%Y-%m-%d")

    for deadline in data["deadlines"]:
        if deadline.get("done") or deadline.get("reminded"):
            continue

        due = deadline["due"]
        task= deadline["task"]

        # Tomorrow's deadline
        if due == tomorrow:
            speak_fn(
                f"Ankit! You have '{task}' due tomorrow. "
                f"Let me open your notes for it."
            )
            # Try to find related notes
            _open_related_files(task, speak_fn)
            deadline["reminded"] = True

        # Today's deadline
        elif due == today_str:
            speak_fn(
                f"Ankit! '{task}' is due TODAY! "
                f"Opening everything you need right now."
            )
            _open_related_files(task, speak_fn)
            deadline["reminded"] = True

    save_deadlines(data)


def _open_related_files(task, speak_fn):
    """Find and open files related to a task."""
    import glob

    task_words  = task.lower().split()
    search_dirs = [
        os.path.join(HOME, "Desktop"),
        os.path.join(HOME, "Documents"),
        os.path.join(HOME, "Downloads"),
    ]

    found = []
    for d in search_dirs:
        for word in task_words:
            if len(word) < 3:
                continue
            # Search for files with task name
            patterns = [
                os.path.join(d, f"*{word}*.pdf"),
                os.path.join(d, f"*{word}*.txt"),
                os.path.join(d, f"*{word}*.py"),
                os.path.join(d, f"*{word}*.docx"),
                os.path.join(d, "**", f"*{word}*"),
            ]
            for pattern in patterns:
                found.extend(glob.glob(pattern, recursive=True)[:2])

    if found:
        for f in found[:2]:
            subprocess.Popen(["code", f])
            speak_fn(f"Opened {os.path.basename(f)} for you.")
    else:
        # Open VS Code so they can start working
        subprocess.Popen(["code", os.path.join(HOME, "Desktop")])
        speak_fn("Opened VS Code. Let's get to work!")


# ══════════════════════════════════════════════════════════════════════════════
#  😴  TIRED DETECTION → AUTO AMBIENT RESPONSE
# ══════════════════════════════════════════════════════════════════════════════

_tiredness_acted = False

def handle_tired_detection(speak_fn):
    """
    When webcam detects Ankit is tired:
    - Dims screen automatically
    - Plays soft lo-fi music
    - Sends a gentle reminder
    """
    global _tiredness_acted

    if _tiredness_acted:
        return

    _tiredness_acted = True

    speak_fn("Ankit, you look really tired. Let me make things easier for you.")

    # Dim screen to 40%
    subprocess.run(["brightnessctl", "set", "40%"], capture_output=True)
    print("[Autonomous]: Dimmed screen for tired Ankit")

    # Enable night mode
    subprocess.run(["redshift", "-O", "3000"], capture_output=True)
    print("[Autonomous]: Night mode enabled")

    # Play soft lo-fi
    import webbrowser
    webbrowser.open("https://www.youtube.com/results?search_query=lofi+sleep+music&autoplay=1")

    speak_fn(
        "I dimmed the screen and put on some soft music. "
        "Please rest for a bit Ankit. The code will wait."
    )


def reset_tiredness_flag():
    """Reset after Ankit takes a break."""
    global _tiredness_acted
    _tiredness_acted = False


# ══════════════════════════════════════════════════════════════════════════════
#  💻  CODING SESSION AUTO-ASSISTANCE
#  Auto-opens relevant files, docs, Stack Overflow based on what Ankit types
# ══════════════════════════════════════════════════════════════════════════════

_last_vscode_file   = None
_code_assist_active = False


def start_code_assistant(speak_fn, ask_ai_fn):
    """
    Background thread — watches VS Code and auto-assists.
    - Opens MDN/docs when working on HTML/CSS
    - Opens Python docs when working on Python
    - Searches Stack Overflow for repeated errors
    """
    global _code_assist_active

    if _code_assist_active:
        return

    _code_assist_active = True

    def _loop():
        global _last_vscode_file, _code_assist_active
        error_count = {}

        while _code_assist_active:
            try:
                # Check if VS Code is open
                ps = subprocess.run(
                    ["pgrep", "-f", "code"],
                    capture_output=True, text=True
                )
                if not ps.stdout.strip():
                    time.sleep(30)
                    continue

                # Get currently open file via VS Code recent files
                recent_file = _get_vscode_active_file()

                if recent_file and recent_file != _last_vscode_file:
                    _last_vscode_file = recent_file
                    ext = os.path.splitext(recent_file)[1].lower()

                    # Auto-open relevant docs
                    docs = {
                        ".html": None,  # don't auto-open, too intrusive
                        ".css":  None,
                        ".py":   None,
                        ".js":   None,
                    }

            except Exception as e:
                print(f"[Code assist error]: {e}")

            time.sleep(60)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()


def _get_vscode_active_file():
    """Try to get the currently active file in VS Code."""
    try:
        # Check recently modified files in common dirs
        import glob
        candidates = []
        for pattern in [
            os.path.join(HOME, "Desktop", "**", "*.py"),
            os.path.join(HOME, "Desktop", "**", "*.js"),
            os.path.join(HOME, "Desktop", "**", "*.html"),
        ]:
            candidates.extend(glob.glob(pattern, recursive=True))

        if not candidates:
            return None

        # Most recently modified
        latest = max(candidates, key=lambda f: os.path.getmtime(f))
        # Only if modified in last 5 minutes
        if time.time() - os.path.getmtime(latest) < 300:
            return latest

    except Exception:
        pass
    return None


def auto_search_error(error_text, speak_fn):
    """Auto search Stack Overflow when error detected."""
    # Extract clean error message for search
    m = re.search(r'((?:Error|Exception|Warning):[^\n]+)', error_text)
    if m:
        query   = m.group(1).replace(" ", "+")
        url     = f"https://stackoverflow.com/search?q={query}+python"
        import webbrowser
        webbrowser.open(url)
        speak_fn(f"Found an error. Opened Stack Overflow to help you fix it.")


# ══════════════════════════════════════════════════════════════════════════════
#  🌙  NIGHT AUTO-ROUTINE
# ══════════════════════════════════════════════════════════════════════════════

_night_routine_done = False

def check_night_routine(speak_fn, ask_ai_fn):
    """
    After midnight — auto runs night routine without asking:
    - Saves all work reminders
    - Dims screen
    - Reminds to sleep
    - Backs up code
    """
    global _night_routine_done

    now  = datetime.now()
    hour = now.hour

    if hour < 1 or hour > 4:
        _night_routine_done = False
        return

    if _night_routine_done:
        return

    _night_routine_done = True

    speak_fn(
        "Ankit... it's past midnight. "
        "Let me take care of a few things while you wrap up."
    )
    time.sleep(1)

    # Auto backup code to git if possible
    ai_friend_dir = os.path.join(HOME, "Desktop", "ai_friend")
    if os.path.exists(os.path.join(ai_friend_dir, ".git")):
        try:
            subprocess.run(
                ["git", "add", "."],
                cwd=ai_friend_dir, capture_output=True
            )
            subprocess.run(
                ["git", "commit", "-m",
                 f"Auto backup by MJ — {now.strftime('%Y-%m-%d %H:%M')}"],
                cwd=ai_friend_dir, capture_output=True
            )
            speak_fn("Auto-backed up your code to git. Good job today!")
        except Exception:
            pass

    # Dim screen
    subprocess.run(["brightnessctl", "set", "30%"], capture_output=True)

    time.sleep(2)
    speak_fn(
        "Please get some sleep Ankit. "
        "Your brain needs rest to code well tomorrow. "
        "I'll be here when you wake up."
    )


# ══════════════════════════════════════════════════════════════════════════════
#  🤖  MAIN AUTONOMOUS MONITOR — runs all decisions in background
# ══════════════════════════════════════════════════════════════════════════════

_autonomous_active = False


def start_autonomous_agent(speak_fn, ask_ai_fn):
    """
    Main background thread — checks all situations and acts automatically.
    This is the brain that makes MJ truly autonomous.
    """
    global _autonomous_active

    if _autonomous_active:
        return "Autonomous agent already running."

    _autonomous_active = True

    def _loop():
        global _autonomous_active

        # Stagger checks to avoid doing everything at once
        last_temp_check    = 0
        last_meal_check    = 0
        last_water_check   = 0
        last_deadline_check= 0
        last_night_check   = 0

        print("[Autonomous Agent]: Started — MJ is now self-aware 🧠")

        while _autonomous_active:
            now = time.time()

            try:
                # ── Temperature check every 2 minutes ────────────────────
                if now - last_temp_check > 120:
                    from commands.system_info import get_temperature
                    temp_str = get_temperature()
                    temp_match = re.search(r'(\d+)', temp_str)
                    if temp_match:
                        temp = int(temp_match.group(1))
                        handle_high_temperature(temp, speak_fn)
                    last_temp_check = now

                # ── Meal reminder every 30 minutes ───────────────────────
                if now - last_meal_check > 1800:
                    check_meal_reminder(speak_fn)
                    last_meal_check = now

                # ── Water reminder every 20 minutes ──────────────────────
                if now - last_water_check > 1200:
                    check_water_reminder(speak_fn)
                    last_water_check = now

                # ── Deadline check every 30 minutes ──────────────────────
                if now - last_deadline_check > 1800:
                    check_deadlines(speak_fn, ask_ai_fn)
                    last_deadline_check = now

                # ── Night routine check every 5 minutes ──────────────────
                if now - last_night_check > 300:
                    check_night_routine(speak_fn, ask_ai_fn)
                    last_night_check = now

            except Exception as e:
                print(f"[Autonomous error]: {e}")

            time.sleep(60)  # main loop every 60 seconds

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return "Autonomous agent started! MJ is now making her own decisions."


def stop_autonomous_agent():
    global _autonomous_active
    _autonomous_active = False
    return "Autonomous agent stopped."


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_autonomous_command(command, speak_fn=None, ask_ai_fn=None):
    """Route autonomous agent commands."""
    c = command.lower().strip()

    # ── Meal logging ──────────────────────────────────────────────────────────
    if any(p in c for p in [
        "i ate", "i had", "i just ate", "had lunch", "had dinner",
        "had breakfast", "khana kha liya", "kha liya", "finished eating"
    ]):
        return log_meal(speak_fn)

    # ── Water logging ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "i drank water", "had water", "drinking water",
        "pani pi liya", "water pi liya"
    ]):
        return log_water(speak_fn)

    # ── Deadline adding ───────────────────────────────────────────────────────
    elif any(p in c for p in [
        "deadline", "due date", "submit by", "assignment due",
        "exam on", "project due", "submission"
    ]):
        # "assignment deadline tomorrow" or "project due on 20th"
        import re as _re
        m = _re.search(
            r"(.+?)\s+(?:deadline|due|submit|submission)\s+(?:on\s+|by\s+)?(.+)",
            c, _re.IGNORECASE
        )
        if m:
            task = m.group(1).strip()
            due  = m.group(2).strip()
            if speak_fn:
                return add_deadline(task, due, speak_fn)

    # ── Force check deadlines ─────────────────────────────────────────────────
    elif any(p in c for p in [
        "check deadlines", "my deadlines", "upcoming deadlines",
        "what's due", "any deadlines"
    ]):
        check_deadlines(speak_fn, ask_ai_fn)
        return "Checked deadlines."

    # ── Autonomous agent control ──────────────────────────────────────────────
    elif any(p in c for p in [
        "start autonomous", "autonomous mode", "self decision mode",
        "start self decision", "mj be autonomous"
    ]):
        if speak_fn and ask_ai_fn:
            return start_autonomous_agent(speak_fn, ask_ai_fn)

    elif any(p in c for p in [
        "stop autonomous", "stop self decision", "manual mode"
    ]):
        return stop_autonomous_agent()

    # ── Night routine ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "goodnight routine", "night mode", "bedtime routine",
        "i'm going to sleep", "going to bed"
    ]):
        if speak_fn:
            check_night_routine(speak_fn, ask_ai_fn)
        return "Night routine activated."

    # ── Stack Overflow search ─────────────────────────────────────────────────
    elif any(p in c for p in [
        "search stack overflow", "find on stackoverflow",
        "look up this error", "search this error"
    ]):
        # Get error from clipboard
        clip = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            capture_output=True, text=True
        ).stdout.strip()
        if clip and speak_fn:
            auto_search_error(clip, speak_fn)
            return "Searched Stack Overflow."
        return "Copy the error first, then say 'search this error'."

    return None