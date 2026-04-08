# brain/mj_brain_upgrade.py
# MJ — Advanced Brain Module
# 1. Long-term Learning — gets smarter over time
# 2. Self Improvement — reads her own mistakes and fixes them
# 3. Decision Making — thinks before acting
# 4. Goal Tracking — tracks Ankit's goals and reminds him

import os
import json
import re
import time
import threading
from datetime import datetime, timedelta

HOME          = os.path.expanduser("~")
LEARNING_FILE = os.path.join(HOME, ".mj_learning.json")
MISTAKES_FILE = os.path.join(HOME, ".mj_mistakes.json")
GOALS_FILE    = os.path.join(HOME, ".mj_goals.json")
DECISIONS_FILE= os.path.join(HOME, ".mj_decisions.json")


# ══════════════════════════════════════════════════════════════════════════════
#  🧠 1. LONG-TERM LEARNING — MJ gets smarter the more you use her
# ══════════════════════════════════════════════════════════════════════════════

def load_learning():
    if os.path.exists(LEARNING_FILE):
        try:
            with open(LEARNING_FILE) as f:
                return json.load(f)
        except:
            pass
    return {
        "command_frequency": {},   # how often each command is used
        "preferred_responses": {}, # what responses Ankit liked
        "daily_patterns": {},      # time-based usage patterns
        "learned_contacts": {},    # contact name corrections
        "learned_shortcuts": {},   # "play my playlist" → "play lo-fi"
        "correction_history": [],  # things Ankit corrected MJ on
    }

def save_learning(data):
    with open(LEARNING_FILE, "w") as f:
        json.dump(data, f, indent=2)


def learn_from_command(command, result, feedback=None):
    """
    Learn from every command Ankit gives.
    Tracks frequency, patterns, success rate.
    """
    data = load_learning()
    hour = datetime.now().hour
    day  = datetime.now().strftime("%A").lower()  # monday, tuesday etc

    # Track command frequency
    key = command[:50].lower()
    data["command_frequency"][key] = data["command_frequency"].get(key, 0) + 1

    # Track daily patterns — what does Ankit do at what time
    time_key = f"{day}_{hour}"
    if time_key not in data["daily_patterns"]:
        data["daily_patterns"][time_key] = []
    data["daily_patterns"][time_key].append(key)
    # Keep only last 5 per slot
    data["daily_patterns"][time_key] = data["daily_patterns"][time_key][-5:]

    # Track positive feedback
    if feedback == "good":
        data["preferred_responses"][key] = result

    save_learning(data)


def learn_correction(wrong, correct):
    """
    Ankit corrects MJ — she remembers the correction forever.
    'No MJ, Rajesh means Rajesh MCA Amt not Rajesh Sharma'
    """
    data = load_learning()
    data["correction_history"].append({
        "date":    datetime.now().strftime("%Y-%m-%d"),
        "wrong":   wrong,
        "correct": correct
    })
    data["correction_history"] = data["correction_history"][-50:]
    save_learning(data)
    return f"Got it! I'll remember that correction."


def add_shortcut(trigger, action):
    """
    Teach MJ shortcuts.
    'MJ when I say play my playlist, play lo-fi hip hop'
    """
    data = load_learning()
    data["learned_shortcuts"][trigger.lower()] = action
    save_learning(data)
    return f"Shortcut saved! When you say '{trigger}' I'll '{action}'."


def check_shortcut(command):
    """Check if command matches a learned shortcut."""
    data = load_learning()
    for trigger, action in data["learned_shortcuts"].items():
        if trigger in command.lower():
            return action
    return None


def get_predictive_suggestion(speak_fn):
    """
    Based on time and patterns, suggest what Ankit might want.
    'It's 10pm, you usually play lo-fi around now. Want me to play it?'
    """
    data    = load_learning()
    hour    = datetime.now().hour
    day     = datetime.now().strftime("%A").lower()
    time_key= f"{day}_{hour}"

    patterns = data["daily_patterns"].get(time_key, [])
    if not patterns:
        return None

    # Find most common command at this time
    freq = {}
    for p in patterns:
        freq[p] = freq.get(p, 0) + 1
    top = max(freq, key=freq.get)

    if freq[top] >= 2:  # only suggest if done at least twice
        speak_fn(f"Hey Ankit, you usually {top} around this time. Want me to do it?")
        return top

    return None


def get_learning_summary():
    """What has MJ learned so far."""
    data      = load_learning()
    freq      = data["command_frequency"]
    shortcuts = data["learned_shortcuts"]
    fixes     = data["correction_history"]

    if not freq:
        return "I'm still learning your patterns. Use me more and I'll get smarter!"

    top_cmds = sorted(freq.items(), key=lambda x: x[1], reverse=True)[:3]
    top_str  = ", ".join([f"'{c}' ({n} times)" for c, n in top_cmds])

    parts = [f"I've learned from {sum(freq.values())} commands so far."]
    parts.append(f"Your top commands are: {top_str}.")
    if shortcuts:
        parts.append(f"I know {len(shortcuts)} shortcut(s) you taught me.")
    if fixes:
        parts.append(f"I've remembered {len(fixes)} correction(s) you gave me.")

    return " ".join(parts)


# ══════════════════════════════════════════════════════════════════════════════
#  🔧 2. SELF IMPROVEMENT — MJ reads her mistakes and fixes them
# ══════════════════════════════════════════════════════════════════════════════

def load_mistakes():
    if os.path.exists(MISTAKES_FILE):
        try:
            with open(MISTAKES_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"mistakes": [], "fixed": [], "patterns": {}}

def save_mistakes(data):
    with open(MISTAKES_FILE, "w") as f:
        json.dump(data, f, indent=2)


def log_mistake(command, wrong_result, reason=None):
    """
    Log when MJ does something wrong.
    Called when Ankit says 'that was wrong' or 'no MJ'.
    """
    data = load_mistakes()
    data["mistakes"].append({
        "date":    datetime.now().strftime("%Y-%m-%d %H:%M"),
        "command": command,
        "result":  wrong_result,
        "reason":  reason or "User indicated this was wrong",
        "fixed":   False
    })
    data["mistakes"] = data["mistakes"][-100:]

    # Track error patterns
    cmd_type = command.split()[0] if command else "unknown"
    data["patterns"][cmd_type] = data["patterns"].get(cmd_type, 0) + 1

    save_mistakes(data)


def mark_mistake_fixed(command):
    """Mark a mistake as fixed after correction."""
    data = load_mistakes()
    for m in data["mistakes"]:
        if command in m["command"] and not m["fixed"]:
            m["fixed"] = True
            data["fixed"].append(m)
            break
    save_mistakes(data)


def get_mistake_patterns(ask_ai_fn):
    """
    Analyze mistake patterns using AI and suggest improvements.
    'MJ what are you getting wrong?'
    """
    data     = load_mistakes()
    mistakes = data["mistakes"][-20:]

    if not mistakes:
        return "I haven't made any logged mistakes yet! Or you haven't corrected me."

    unfixed = [m for m in mistakes if not m["fixed"]]
    fixed   = [m for m in mistakes if m["fixed"]]

    summary = f"I've made {len(mistakes)} mistakes total. {len(fixed)} fixed, {len(unfixed)} still pending."

    if unfixed and ask_ai_fn:
        mistake_text = "\n".join([f"- {m['command']}: {m['reason']}" for m in unfixed[:5]])
        analysis = ask_ai_fn(
            f"Analyze these mistakes an AI assistant made and suggest in 2 sentences "
            f"what pattern is causing them and how to fix it:\n{mistake_text}",
            use_history=False
        )
        summary += f" Analysis: {analysis}"

    return summary


def detect_mistake_signal(command):
    """
    Detect if Ankit is signaling MJ made a mistake.
    'no that's wrong', 'not that', 'wrong MJ' etc.
    """
    MISTAKE_SIGNALS = [
        "that was wrong", "wrong mj", "no mj", "not that",
        "that's not right", "incorrect", "you messed up",
        "that's wrong", "no not that", "wrong answer",
        "nahi yaar", "galat", "ye nahi tha"
    ]
    c = command.lower()
    return any(s in c for s in MISTAKE_SIGNALS)


# ══════════════════════════════════════════════════════════════════════════════
#  🤔 3. DECISION MAKING — MJ thinks before acting
# ══════════════════════════════════════════════════════════════════════════════

def load_decisions():
    if os.path.exists(DECISIONS_FILE):
        try:
            with open(DECISIONS_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"history": [], "pending": None}

def save_decisions(data):
    with open(DECISIONS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def think_before_acting(command, context, ask_ai_fn):
    """
    For complex or ambiguous commands, MJ thinks first.
    Returns (should_proceed, reasoning, clarification_needed)
    """
    # Simple commands — just do it, no thinking needed
    SIMPLE_COMMANDS = [
        "open", "close", "play", "stop", "volume",
        "weather", "time", "date", "news", "battery"
    ]
    c = command.lower()
    if any(w in c for w in SIMPLE_COMMANDS):
        return True, None, None

    # Ambiguous commands — think first
    AMBIGUOUS_SIGNALS = [
        "delete everything", "close all", "send to everyone",
        "remove all", "clear all", "reset everything"
    ]
    if any(s in c for s in AMBIGUOUS_SIGNALS):
        return False, "This affects everything", f"Did you mean {command}? This could affect a lot. Be specific."

    # Multi-step command — plan it out
    if " and then " in c or c.count(" and ") >= 2:
        if ask_ai_fn:
            plan = ask_ai_fn(
                f"Break this into steps and identify any risks: '{command}'. "
                f"Reply in 1-2 sentences only.",
                use_history=False
            )
            log_decision(command, plan)
            return True, plan, None

    return True, None, None


def log_decision(command, reasoning):
    """Log MJ's decision-making process."""
    data = load_decisions()
    data["history"].append({
        "time":      datetime.now().strftime("%Y-%m-%d %H:%M"),
        "command":   command,
        "reasoning": reasoning
    })
    data["history"] = data["history"][-50:]
    save_decisions(data)


def get_decision_history():
    """Show MJ's recent decision reasoning."""
    data    = load_decisions()
    history = data["history"][-5:]
    if not history:
        return "No complex decisions logged yet."
    lines = [f"[{d['time']}] '{d['command']}' → {d['reasoning']}" for d in history]
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
#  🎯 4. GOAL TRACKING — tracks Ankit's goals and reminds him
# ══════════════════════════════════════════════════════════════════════════════

def load_goals():
    if os.path.exists(GOALS_FILE):
        try:
            with open(GOALS_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"goals": []}

def save_goals(data):
    with open(GOALS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def add_goal(goal_text, frequency="daily", target_days=30):
    """
    Add a goal MJ will track.
    'MJ I want to learn DSA every day'
    'MJ remind me to exercise 3 times a week'
    """
    data = load_goals()
    goal = {
        "id":           len(data["goals"]) + 1,
        "goal":         goal_text,
        "frequency":    frequency,   # daily, weekly, custom
        "target_days":  target_days,
        "created":      datetime.now().strftime("%Y-%m-%d"),
        "last_done":    None,
        "streak":       0,
        "total_done":   0,
        "active":       True,
        "check_ins":    []
    }
    data["goals"].append(goal)
    save_goals(data)
    return f"Goal set! I'll track '{goal_text}' for you and remind you if you skip."


def mark_goal_done(goal_id_or_name):
    """Mark a goal as done for today. 'MJ I did DSA today'"""
    data  = load_goals()
    today = datetime.now().strftime("%Y-%m-%d")

    for goal in data["goals"]:
        match = (
            str(goal["id"]) == str(goal_id_or_name) or
            goal_id_or_name.lower() in goal["goal"].lower()
        )
        if match and goal["active"]:
            # Check if already done today
            if goal["last_done"] == today:
                save_goals(data)
                return f"You already marked '{goal['goal']}' done today! Great consistency!"

            # Update streak
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            if goal["last_done"] == yesterday:
                goal["streak"] += 1
            else:
                goal["streak"] = 1  # reset streak if missed a day

            goal["last_done"]  = today
            goal["total_done"] += 1
            goal["check_ins"].append(today)
            goal["check_ins"]  = goal["check_ins"][-30:]

            save_goals(data)

            streak = goal["streak"]
            if streak >= 7:
                return f"Done! '{goal['goal']}' marked. 🔥 {streak} day streak! You're on fire yaar!"
            elif streak >= 3:
                return f"Done! '{goal['goal']}' marked. {streak} days in a row, keep going!"
            else:
                return f"Done! '{goal['goal']}' marked. Keep it up!"

    return f"Goal not found. Say 'my goals' to see your active goals."


def check_goal_reminders(speak_fn):
    """
    Check all goals and remind Ankit if he's slipping.
    Run this periodically from main.py.
    """
    data  = load_goals()
    today = datetime.now().strftime("%Y-%m-%d")
    hour  = datetime.now().hour

    # Only remind in evening (7pm-10pm) — not too annoying
    if not (19 <= hour <= 22):
        return

    for goal in data["goals"]:
        if not goal["active"]:
            continue

        last = goal.get("last_done")
        if not last:
            days_missed = (datetime.now() - datetime.strptime(goal["created"], "%Y-%m-%d")).days
        else:
            days_missed = (datetime.now() - datetime.strptime(last, "%Y-%m-%d")).days

        # Remind based on frequency
        if goal["frequency"] == "daily" and days_missed >= 1:
            streak = goal["streak"]
            if days_missed == 1:
                speak_fn(f"Hey Ankit, you haven't done '{goal['goal']}' today yet. Don't break your streak!")
            elif days_missed == 2:
                speak_fn(f"Bro, it's been 2 days since '{goal['goal']}'. You had a {streak} day streak — don't lose it yaar!")
            elif days_missed >= 3:
                speak_fn(f"Ankit yaar, {days_missed} days without '{goal['goal']}'. You told me this was important to you. Get back on track!")

        elif goal["frequency"] == "weekly" and days_missed >= 7:
            speak_fn(f"Hey, it's been a week since '{goal['goal']}'. Time to do it!")


def list_goals():
    """List all active goals with progress."""
    data  = load_goals()
    goals = [g for g in data["goals"] if g["active"]]

    if not goals:
        return "You have no active goals. Say 'I want to learn DSA every day' and I'll track it!"

    today  = datetime.now().strftime("%Y-%m-%d")
    lines  = []
    for g in goals:
        last      = g.get("last_done", "never")
        streak    = g.get("streak", 0)
        done_today= "✅" if last == today else "❌"
        lines.append(
            f"{done_today} Goal {g['id']}: '{g['goal']}' — "
            f"streak: {streak} days, total: {g['total_done']} times"
        )

    return "Your goals:\n" + "\n".join(lines)


def delete_goal(goal_id_or_name):
    """Remove a goal."""
    data = load_goals()
    for goal in data["goals"]:
        if (str(goal["id"]) == str(goal_id_or_name) or
                goal_id_or_name.lower() in goal["goal"].lower()):
            goal["active"] = False
            save_goals(data)
            return f"Goal '{goal['goal']}' removed."
    return "Goal not found."


def start_goal_reminder_loop(speak_fn):
    """Background thread that checks goals every hour."""
    def _loop():
        while True:
            try:
                check_goal_reminders(speak_fn)
            except Exception as e:
                print(f"[Goal tracker error]: {e}")
            time.sleep(3600)  # check every hour

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print("🎯 Goal tracker started")


# ══════════════════════════════════════════════════════════════════════════════
#  DETECT GOAL/LEARNING COMMANDS FROM NATURAL SPEECH
# ══════════════════════════════════════════════════════════════════════════════

def detect_goal_statement(text):
    """
    Detect if Ankit is setting a goal naturally.
    'I want to learn DSA' → add goal
    'I did DSA today' → mark done
    'I want to exercise every day' → add goal
    """
    t = text.lower()

    # Goal setting patterns
    goal_patterns = [
        r"i want to\s+(.+?)(?:\s+every\s+day|\s+daily|\s+regularly)?$",
        r"i(?:'m going to| will| am going to)\s+(.+?)\s+every\s+(?:day|week)",
        r"my goal is to\s+(.+)",
        r"i need to\s+(.+?)\s+(?:daily|every day|regularly)",
        r"remind me to\s+(.+?)\s+every\s+(?:day|week)",
        r"track\s+(?:my\s+)?(.+?)\s+(?:goal|progress|habit)",
    ]

    import re
    for pattern in goal_patterns:
        m = re.search(pattern, t, re.IGNORECASE)
        if m:
            goal = m.group(1).strip()
            freq = "weekly" if "week" in t else "daily"
            return ("set_goal", goal, freq)

    # Goal completion patterns
    done_patterns = [
        r"i did\s+(.+?)\s+today",
        r"i(?:'ve)? completed\s+(.+)",
        r"done with\s+(.+?)\s+today",
        r"finished\s+(.+?)\s+today",
        r"practiced\s+(.+?)\s+today",
        r"(.+?)\s+kar\s+liya\s+aaj",
    ]
    for pattern in done_patterns:
        m = re.search(pattern, t, re.IGNORECASE)
        if m:
            return ("mark_done", m.group(1).strip(), None)

    return None


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_brain_command(command, speak_fn=None, ask_ai_fn=None):
    """Route all brain upgrade commands. Returns response or None."""
    c = command.lower().strip()

    # ── Learning ──────────────────────────────────────────────────────────────
    if any(p in c for p in ["what have you learned", "your learning", "how smart are you"]):
        return get_learning_summary()

    elif any(p in c for p in ["when i say", "shortcut", "teach you"]):
        # "when I say play my playlist, play lo-fi"
        import re as _re
        m = _re.search(r"when\s+i\s+say\s+(.+?),?\s+(?:you\s+)?(.+)", c)
        if m:
            return add_shortcut(m.group(1).strip(), m.group(2).strip())

    elif detect_mistake_signal(command):
        log_mistake(command, "Previous response", "User indicated mistake")
        return "Sorry about that! I've logged this mistake. What should I have done instead?"

    elif any(p in c for p in ["no mj correct answer is", "correct answer", "right answer is"]):
        import re as _re
        m = _re.search(r"(?:correct|right)\s+answer\s+is\s+(.+)", c)
        if m:
            learn_correction(command, m.group(1))
            return "Got it, I've learned the correct answer!"

    # ── Self improvement ──────────────────────────────────────────────────────
    elif any(p in c for p in [
        "what are you getting wrong", "your mistakes",
        "self improve", "analyze mistakes", "what went wrong"
    ]):
        if ask_ai_fn:
            return get_mistake_patterns(ask_ai_fn)

    elif any(p in c for p in ["decision history", "how did you decide", "your reasoning"]):
        return get_decision_history()

    # ── Goals ─────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "my goals", "list goals", "show goals",
        "goal progress", "my habits", "track my"
    ]):
        return list_goals()

    elif any(p in c for p in ["add goal", "set goal", "new goal", "i want to learn", "i want to"]):
        import re as _re
        m = _re.search(r"(?:add|set|new)?\s*goal\s*:?\s*(.+)", c)
        if not m:
            m = _re.search(r"i want to\s+(.+)", c)
        if m:
            freq = "weekly" if "week" in c else "daily"
            return add_goal(m.group(1).strip(), freq)

    elif any(p in c for p in ["i did", "i completed", "done with", "finished", "practiced"]):
        detected = detect_goal_statement(command)
        if detected and detected[0] == "mark_done":
            return mark_goal_done(detected[1])

    elif any(p in c for p in ["delete goal", "remove goal", "stop tracking"]):
        import re as _re
        m = _re.search(r"(?:delete|remove|stop tracking)\s+(?:goal\s+)?(.+)", c)
        if m:
            return delete_goal(m.group(1).strip())

    # ── Auto-detect goal from natural speech ──────────────────────────────────
    detected = detect_goal_statement(command)
    if detected:
        action, goal, freq = detected
        if action == "set_goal":
            return add_goal(goal, freq or "daily")
        elif action == "mark_done":
            return mark_goal_done(goal)

    # ── Shortcut check ────────────────────────────────────────────────────────
    shortcut = check_shortcut(command)
    if shortcut:
        return f"Running your shortcut: {shortcut}"

    return None