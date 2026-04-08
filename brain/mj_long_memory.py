# brain/mj_long_memory.py
# MJ — Long Context Memory Module
# Remembers EVERY conversation forever
# Builds a complete model of who Ankit is over months
# Connects dots across weeks and months

import os
import re
import json
import time
import threading
from datetime import datetime, timedelta
from collections import defaultdict

HOME         = os.path.expanduser("~")
CONV_DIR     = os.path.join(HOME, ".mj_conversations")
PROFILE_FILE = os.path.join(HOME, ".mj_ankit_profile.json")
DOTS_FILE    = os.path.join(HOME, ".mj_dots.json")  # things to connect later

os.makedirs(CONV_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
#  💾 CONVERSATION STORAGE — save EVERY message forever
# ══════════════════════════════════════════════════════════════════════════════

def get_conv_file(date=None):
    """Get conversation file path for a given date."""
    d = date or datetime.now().strftime("%Y-%m-%d")
    return os.path.join(CONV_DIR, f"conv_{d}.json")


def save_message(role, content, metadata=None):
    """
    Save every single message permanently.
    role: 'user' or 'mj'
    """
    path = get_conv_file()
    conv = []

    if os.path.exists(path):
        try:
            with open(path) as f:
                conv = json.load(f)
        except:
            conv = []

    entry = {
        "time":     datetime.now().strftime("%H:%M:%S"),
        "role":     role,
        "content":  content,
        "metadata": metadata or {}
    }
    conv.append(entry)

    with open(path, "w") as f:
        json.dump(conv, f, indent=2)


def load_day_conversations(date):
    """Load all conversations from a specific date."""
    path = get_conv_file(date)
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except:
            pass
    return []


def load_date_range(start_date, end_date=None):
    """Load conversations between two dates."""
    end = end_date or datetime.now().strftime("%Y-%m-%d")
    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt   = datetime.strptime(end, "%Y-%m-%d")

    all_convs = []
    current   = start_dt
    while current <= end_dt:
        date_str = current.strftime("%Y-%m-%d")
        convs    = load_day_conversations(date_str)
        if convs:
            all_convs.extend([
                {**c, "date": date_str} for c in convs
            ])
        current += timedelta(days=1)

    return all_convs


def search_conversations(query, days_back=30):
    """Search through past conversations for a keyword."""
    results  = []
    end_dt   = datetime.now()
    start_dt = end_dt - timedelta(days=days_back)
    current  = start_dt

    while current <= end_dt:
        date_str = current.strftime("%Y-%m-%d")
        convs    = load_day_conversations(date_str)
        for c in convs:
            if query.lower() in c.get("content", "").lower():
                results.append({
                    "date":    date_str,
                    "time":    c.get("time", ""),
                    "role":    c.get("role", ""),
                    "content": c.get("content", "")
                })
        current += timedelta(days=1)

    return results


def get_all_conversation_dates():
    """Get list of all dates with saved conversations."""
    dates = []
    for fname in sorted(os.listdir(CONV_DIR)):
        if fname.startswith("conv_") and fname.endswith(".json"):
            date = fname.replace("conv_", "").replace(".json", "")
            dates.append(date)
    return dates


def get_conversation_stats():
    """How many conversations, total messages, etc."""
    dates   = get_all_conversation_dates()
    total   = 0
    user_msgs = 0

    for d in dates:
        convs = load_day_conversations(d)
        total += len(convs)
        user_msgs += sum(1 for c in convs if c.get("role") == "user")

    return {
        "total_days":     len(dates),
        "total_messages": total,
        "user_messages":  user_msgs,
        "first_date":     dates[0] if dates else None,
        "last_date":      dates[-1] if dates else None,
    }


# ══════════════════════════════════════════════════════════════════════════════
#  👤 ANKIT'S COMPLETE PROFILE — built over months
# ══════════════════════════════════════════════════════════════════════════════

DEFAULT_PROFILE = {
    # Personal
    "name":          "Ankit",
    "college":       "MCA",
    "city":          "Nagpur",
    "linux_user":    "kali",

    # Relationships
    "important_people": {
        "Prachi": {
            "relation":    "girlfriend",
            "met":         "15 Nov 2025",
            "status":      "separated due to her mom, still in contact",
            "details":     "She used to come at 10am, temple visits, tiffin, very loving",
            "gift":        "Swami Samarth tache on 5 Feb 2026",
            "items_kept":  ["black bottle", "clutch", "google frame spectacles", "shirt"],
        }
    },

    # Goals & Interests — updated as MJ learns
    "stated_goals":     [],  # things Ankit said he wants to do
    "interests":        [],  # topics he talks about
    "skills":           ["Python", "MCA coursework", "AI", "Linux"],
    "projects":         ["MJ AI assistant"],

    # Patterns
    "sleep_pattern":    "late night",
    "mood_triggers":    {
        "sad":   ["late night", "missing prachi", "exam stress"],
        "happy": ["coding success", "good news", "prachi contact"],
    },

    # Preferences
    "music":            "lo-fi",
    "browser":          "firefox",
    "editor":           "vscode",

    # Meta
    "profile_updated":  datetime.now().strftime("%Y-%m-%d"),
    "total_sessions":   0,
}


def load_profile():
    if os.path.exists(PROFILE_FILE):
        try:
            with open(PROFILE_FILE) as f:
                data = json.load(f)
                # Merge missing keys from default
                for k, v in DEFAULT_PROFILE.items():
                    if k not in data:
                        data[k] = v
                return data
        except:
            pass
    # First time — save default profile
    with open(PROFILE_FILE, "w") as f:
        json.dump(DEFAULT_PROFILE, f, indent=2)
    return DEFAULT_PROFILE.copy()


def save_profile(profile):
    profile["profile_updated"] = datetime.now().strftime("%Y-%m-%d")
    with open(PROFILE_FILE, "w") as f:
        json.dump(profile, f, indent=2)


def update_profile_from_message(text, ask_ai_fn=None):
    """
    Automatically extract profile-worthy info from what Ankit says.
    Updates profile silently in background.
    """
    profile = load_profile()
    t       = text.lower()
    changed = False

    # Detect new goals being stated
    GOAL_PATTERNS = [
        r"i want to (?:learn|study|build|create|make|start)\s+(.+?)(?:\.|$)",
        r"i(?:'m going to| will| am going to)\s+(.+?)(?:\.|$)",
        r"my goal is to\s+(.+?)(?:\.|$)",
        r"i need to learn\s+(.+?)(?:\.|$)",
        r"planning to\s+(.+?)(?:\.|$)",
    ]
    for pattern in GOAL_PATTERNS:
        m = re.search(pattern, t)
        if m:
            goal = m.group(1).strip()[:80]
            if goal and goal not in profile["stated_goals"]:
                profile["stated_goals"].append({
                    "goal":    goal,
                    "date":    datetime.now().strftime("%Y-%m-%d"),
                    "done":    False,
                    "reminded": False
                })
                changed = True
                print(f"[Profile]: New goal detected: {goal}")

    # Detect interests
    INTEREST_KEYWORDS = [
        "i love", "i like", "i enjoy", "i'm interested in",
        "i want to know about", "tell me about", "i'm learning"
    ]
    for kw in INTEREST_KEYWORDS:
        if kw in t:
            idx   = t.index(kw) + len(kw)
            topic = t[idx:idx+40].strip().split(".")[0].strip()
            if topic and len(topic) > 2 and topic not in profile["interests"]:
                profile["interests"].append(topic)
                changed = True

    # Detect music preferences
    if "play" in t or "music" in t:
        for genre in ["lo-fi", "lofi", "hip hop", "jazz", "classical",
                      "bollywood", "english", "rock", "pop"]:
            if genre in t:
                profile["music"] = genre
                changed = True

    if changed:
        save_profile(profile)


def get_profile_summary():
    """Return a readable summary of what MJ knows about Ankit."""
    p = load_profile()

    goals = [g["goal"] if isinstance(g, dict) else g
             for g in p.get("stated_goals", [])[-5:]]
    interests = p.get("interests", [])[-5:]

    summary = (
        f"Here's what I know about you Ankit:\n"
        f"College: {p.get('college', 'MCA')}, City: {p.get('city', 'Nagpur')}\n"
        f"Projects: {', '.join(p.get('projects', []))}\n"
        f"Skills: {', '.join(p.get('skills', []))}\n"
    )
    if goals:
        summary += f"Goals you've mentioned: {', '.join(goals)}\n"
    if interests:
        summary += f"Interests: {', '.join(interests)}\n"

    return summary


# ══════════════════════════════════════════════════════════════════════════════
#  🔗 CONNECT THE DOTS — notices patterns across weeks/months
# ══════════════════════════════════════════════════════════════════════════════

def load_dots():
    if os.path.exists(DOTS_FILE):
        try:
            with open(DOTS_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"dots": []}


def save_dots(data):
    with open(DOTS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def add_dot(category, content, date=None):
    """
    Add something worth connecting later.
    category: 'goal', 'emotion', 'mention', 'promise', 'struggle'
    """
    data = load_dots()
    data["dots"].append({
        "date":      date or datetime.now().strftime("%Y-%m-%d"),
        "category":  category,
        "content":   content,
        "connected": False,
        "reminded":  False
    })
    data["dots"] = data["dots"][-200:]
    save_dots(data)


def check_dots(speak_fn, ask_ai_fn=None):
    """
    Check if any dots should be connected now.
    Called once per session.
    """
    data    = load_dots()
    dots    = data["dots"]
    today   = datetime.now()
    profile = load_profile()
    spoke   = False

    for dot in dots:
        if dot.get("reminded"):
            continue

        dot_date = datetime.strptime(dot["date"], "%Y-%m-%d")
        days_ago = (today - dot_date).days

        # ── Unstarted goals ───────────────────────────────────────────────────
        if dot["category"] == "goal" and days_ago >= 7:
            goal = dot["content"]
            msgs = [
                f"Hey Ankit... {days_ago} days ago you said you wanted to {goal}. "
                f"Have you started yet? Main just check kar rahi thi.",
                f"Bro, remember {days_ago} days back you mentioned wanting to {goal}? "
                f"How's that going yaar?",
                f"Ankit... you told me you wanted to {goal} about {days_ago} days ago. "
                f"Still on your mind?",
            ]
            import random
            speak_fn(random.choice(msgs))
            dot["reminded"] = True
            spoke = True

        # ── Repeated struggles ────────────────────────────────────────────────
        elif dot["category"] == "struggle" and days_ago >= 3:
            speak_fn(
                f"Bro, a few days ago you were struggling with {dot['content']}. "
                f"How are you doing with that now?"
            )
            dot["reminded"] = True
            spoke = True

        # ── Promises/intentions ───────────────────────────────────────────────
        elif dot["category"] == "promise" and days_ago >= 5:
            speak_fn(
                f"Hey, {days_ago} days ago you said you were going to {dot['content']}. "
                f"Did you get to it?"
            )
            dot["reminded"] = True
            spoke = True

        if spoke:
            break  # Only one dot per session — not overwhelming

    # Also check profile goals
    for goal in profile.get("stated_goals", []):
        if isinstance(goal, dict) and not goal.get("reminded"):
            goal_date = datetime.strptime(
                goal.get("date", datetime.now().strftime("%Y-%m-%d")),
                "%Y-%m-%d"
            )
            days_ago = (today - goal_date).days
            if days_ago >= 14 and not spoke:
                speak_fn(
                    f"Ankit yaar... 2 weeks ago you mentioned wanting to {goal['goal']}. "
                    f"You haven't talked about it since. Still want to do it?"
                )
                goal["reminded"] = True
                save_profile(profile)
                spoke = True
                break

    save_dots(data)


def detect_and_save_dots(text):
    """Auto-detect dot-worthy content from what Ankit says."""
    t = text.lower()

    # Goals
    if any(p in t for p in ["i want to", "i'm going to", "i will", "planning to"]):
        add_dot("goal", text[:100])

    # Struggles
    if any(p in t for p in ["struggling with", "can't understand",
                              "don't know how to", "stuck on", "problem with"]):
        m = re.search(r"(?:struggling with|stuck on|problem with)\s+(.+?)(?:\.|$)", t)
        if m:
            add_dot("struggle", m.group(1).strip()[:80])

    # Promises
    if any(p in t for p in ["i'll", "i will", "tomorrow i", "going to start"]):
        add_dot("promise", text[:100])

    # Emotional moments worth remembering
    if any(p in t for p in ["really happy", "very sad", "crying", "best day",
                              "worst day", "i did it", "i achieved"]):
        add_dot("emotion", text[:100])


# ══════════════════════════════════════════════════════════════════════════════
#  🔍 WHAT DID WE TALK ABOUT — natural language date queries
# ══════════════════════════════════════════════════════════════════════════════

def parse_date_query(query):
    """
    Parse natural language date queries.
    'last Tuesday', 'yesterday', '3 days ago', 'last week', 'on Monday'
    Returns (start_date, end_date) strings.
    """
    q   = query.lower()
    now = datetime.now()

    # "yesterday"
    if "yesterday" in q:
        d = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        return d, d

    # "today"
    if "today" in q:
        d = now.strftime("%Y-%m-%d")
        return d, d

    # "X days ago"
    m = re.search(r"(\d+)\s+days?\s+ago", q)
    if m:
        d = (now - timedelta(days=int(m.group(1)))).strftime("%Y-%m-%d")
        return d, d

    # "last week"
    if "last week" in q:
        end   = (now - timedelta(days=now.weekday() + 1)).strftime("%Y-%m-%d")
        start = (now - timedelta(days=now.weekday() + 7)).strftime("%Y-%m-%d")
        return start, end

    # "this week"
    if "this week" in q:
        start = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
        return start, now.strftime("%Y-%m-%d")

    # "last Monday/Tuesday/..." 
    DAYS = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
    for i, day in enumerate(DAYS):
        if day in q:
            days_back = (now.weekday() - i) % 7
            if days_back == 0:
                days_back = 7
            if "last" in q:
                days_back += 7
            d = (now - timedelta(days=days_back)).strftime("%Y-%m-%d")
            return d, d

    # "last month"
    if "last month" in q:
        first_this = now.replace(day=1)
        last_m     = first_this - timedelta(days=1)
        start      = last_m.replace(day=1).strftime("%Y-%m-%d")
        end        = last_m.strftime("%Y-%m-%d")
        return start, end

    # "X weeks ago"
    m = re.search(r"(\d+)\s+weeks?\s+ago", q)
    if m:
        weeks = int(m.group(1))
        end   = (now - timedelta(weeks=weeks-1, days=now.weekday())).strftime("%Y-%m-%d")
        start = (now - timedelta(weeks=weeks, days=now.weekday())).strftime("%Y-%m-%d")
        return start, end

    # Default: last 7 days
    return (now - timedelta(days=7)).strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d")


def recall_conversation(query, ask_ai_fn, speak_fn=None):
    """
    Answer 'what did we talk about last Tuesday?' type questions.
    """
    start, end = parse_date_query(query)

    if speak_fn:
        speak_fn(f"Let me check our conversations from {start}...")

    convs = load_date_range(start, end)

    if not convs:
        return f"I don't have any conversations saved from that time period."

    # Format for AI
    conv_text = "\n".join([
        f"[{c.get('date','')} {c.get('time','')}] "
        f"{'Ankit' if c['role']=='user' else 'MJ'}: {c['content'][:100]}"
        for c in convs[:50]
    ])

    if ask_ai_fn:
        summary = ask_ai_fn(
            f"These are our past conversations:\n{conv_text}\n\n"
            f"Question: {query}\n"
            f"Answer naturally in 2-3 sentences like a friend recalling a conversation.",
            use_history=False
        )
        if speak_fn:
            speak_fn(summary)
        return summary

    # Fallback — simple summary
    total    = len(convs)
    user_msg = [c for c in convs if c["role"] == "user"]
    if user_msg:
        first = user_msg[0]["content"][:60]
        return (
            f"Found {total} messages from that period. "
            f"You started by saying: '{first}'"
        )

    return f"Found {total} messages but couldn't summarize them."


def search_past_conversations(keyword, ask_ai_fn=None, speak_fn=None):
    """
    Search ALL past conversations for a keyword/topic.
    'MJ when did I mention DSA?'
    'MJ did I ever talk about getting a job?'
    """
    if speak_fn:
        speak_fn(f"Searching all our conversations for '{keyword}'...")

    results = search_conversations(keyword, days_back=365)

    if not results:
        return f"I couldn't find any mention of '{keyword}' in our conversations."

    if ask_ai_fn:
        sample = "\n".join([
            f"[{r['date']}]: {r['content'][:80]}"
            for r in results[:10]
        ])
        summary = ask_ai_fn(
            f"Ankit asked me to search our past conversations for '{keyword}'. "
            f"Here are the relevant messages I found:\n{sample}\n\n"
            f"Summarize what was discussed and when, naturally in 2-3 sentences.",
            use_history=False
        )
        if speak_fn:
            speak_fn(summary)
        return summary

    count = len(results)
    dates = list(set([r["date"] for r in results]))[:3]
    return (
        f"Found {count} mention(s) of '{keyword}'. "
        f"Dates: {', '.join(dates)}."
    )


# ══════════════════════════════════════════════════════════════════════════════
#  📊 MEMORY INSIGHTS — deep patterns over months
# ══════════════════════════════════════════════════════════════════════════════

def get_memory_insights(ask_ai_fn, speak_fn=None):
    """
    Analyze ALL conversations and generate deep insights.
    'MJ what patterns have you noticed about me?'
    """
    if speak_fn:
        speak_fn("Let me think about everything I know about you...")

    # Get last 30 days of conversations
    end   = datetime.now()
    start = end - timedelta(days=30)
    convs = load_date_range(
        start.strftime("%Y-%m-%d"),
        end.strftime("%Y-%m-%d")
    )

    if not convs:
        return "I don't have enough conversation history yet to find patterns."

    # Extract user messages only
    user_msgs = [
        c["content"] for c in convs
        if c.get("role") == "user"
    ][:100]

    all_text = " ".join(user_msgs)

    profile = load_profile()
    stats   = get_conversation_stats()

    if ask_ai_fn:
        insights = ask_ai_fn(
            f"Based on these conversations with Ankit over the past month, "
            f"identify 3-4 meaningful patterns about his life, mood, habits, "
            f"or concerns. Speak naturally like a caring friend who has been "
            f"paying attention:\n\n{all_text[:3000]}",
            use_history=False
        )
        if speak_fn:
            speak_fn(insights)
        return insights

    return (
        f"I've had {stats['total_messages']} messages across "
        f"{stats['total_days']} days with you."
    )


def get_emotional_timeline(ask_ai_fn=None):
    """How has Ankit's mood been trending over time?"""
    end   = datetime.now()
    start = end - timedelta(days=14)
    convs = load_date_range(
        start.strftime("%Y-%m-%d"),
        end.strftime("%Y-%m-%d")
    )

    if not convs:
        return "Not enough data for emotional timeline."

    # Simple keyword-based mood per day
    SAD_WORDS  = ["sad", "alone", "miss", "cry", "hurt", "tired", "lonely",
                  "prachi", "overthink", "can't sleep"]
    HAPPY_WORDS= ["happy", "great", "done", "achieved", "good", "amazing",
                  "excited", "love", "proud"]

    daily_mood = defaultdict(lambda: {"sad": 0, "happy": 0, "total": 0})
    for c in convs:
        if c.get("role") != "user":
            continue
        d    = c.get("date", "")
        text = c.get("content", "").lower()
        daily_mood[d]["total"] += 1
        if any(w in text for w in SAD_WORDS):
            daily_mood[d]["sad"] += 1
        if any(w in text for w in HAPPY_WORDS):
            daily_mood[d]["happy"] += 1

    lines = []
    for date in sorted(daily_mood.keys())[-7:]:
        m     = daily_mood[date]
        total = m["total"]
        if total == 0:
            continue
        sad_pct   = int(m["sad"] / total * 100)
        happy_pct = int(m["happy"] / total * 100)
        mood_icon = "😔" if sad_pct > 30 else "😊" if happy_pct > 30 else "😐"
        lines.append(f"{date}: {mood_icon} (happy {happy_pct}%, sad {sad_pct}%)")

    return "Your mood over the past week:\n" + "\n".join(lines) if lines else "Not enough data."


# ══════════════════════════════════════════════════════════════════════════════
#  🔄 INTEGRATION — hooks for main.py and ai_brain.py
# ══════════════════════════════════════════════════════════════════════════════

def on_message_received(user_text, mj_response):
    """Call this after EVERY conversation exchange."""
    save_message("user", user_text)
    save_message("mj",   mj_response)

    # Update profile silently
    update_profile_from_message(user_text)

    # Detect and save dots
    detect_and_save_dots(user_text)


def get_recent_context_for_prompt(days=3, max_messages=30):
    """
    Get recent conversation context to inject into MJ's prompt.
    Makes MJ remember recent conversations even after restart.
    """
    end   = datetime.now()
    start = end - timedelta(days=days)
    convs = load_date_range(
        start.strftime("%Y-%m-%d"),
        end.strftime("%Y-%m-%d")
    )

    if not convs:
        return ""

    recent = convs[-max_messages:]
    lines  = []
    for c in recent:
        role    = "Ankit" if c["role"] == "user" else "MJ"
        content = c["content"][:80]
        lines.append(f"[{c.get('date','')} {c.get('time','')}] {role}: {content}")

    return (
        "\n\nRECENT CONVERSATION HISTORY (last 3 days):\n"
        + "\n".join(lines)
        + "\n\nUse this context to remember what Ankit has been discussing recently."
    )


def start_memory_background(speak_fn, ask_ai_fn):
    """Background thread for dot-connecting on session start."""
    def _run():
        time.sleep(30)  # wait 30s after startup before connecting dots
        try:
            check_dots(speak_fn, ask_ai_fn)
        except Exception as e:
            print(f"[Memory dots error]: {e}")

    threading.Thread(target=_run, daemon=True).start()


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_memory_command(command, speak_fn=None, ask_ai_fn=None):
    """Route all long memory commands."""
    c = command.lower().strip()

    # ── Recall past conversations ─────────────────────────────────────────────
    if any(p in c for p in [
        "what did we talk about", "what did i say",
        "what were we discussing", "remind me what we talked",
        "what did you tell me"
    ]):
        return recall_conversation(command, ask_ai_fn, speak_fn)

    # ── Search past conversations ─────────────────────────────────────────────
    elif any(p in c for p in [
        "when did i mention", "did i ever talk about",
        "have i talked about", "search conversations",
        "find in our talks", "did i say anything about"
    ]):
        m = re.search(
            r"(?:mention|talk about|say anything about|search for)\s+(.+?)(?:\?|$)",
            c
        )
        keyword = m.group(1).strip() if m else c
        return search_past_conversations(keyword, ask_ai_fn, speak_fn)

    # ── Profile / what MJ knows ───────────────────────────────────────────────
    elif any(p in c for p in [
        "what do you know about me", "my profile",
        "what have you learned about me", "tell me about myself"
    ]):
        if speak_fn:
            speak_fn(get_profile_summary())
        return get_profile_summary()

    # ── Patterns and insights ─────────────────────────────────────────────────
    elif any(p in c for p in [
        "what patterns", "what have you noticed",
        "insights about me", "analyze me",
        "what do you know about my habits"
    ]):
        if ask_ai_fn:
            return get_memory_insights(ask_ai_fn, speak_fn)

    # ── Mood timeline ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "my mood history", "how have i been feeling",
        "emotional timeline", "mood timeline",
        "how was my mood"
    ]):
        result = get_emotional_timeline(ask_ai_fn)
        if speak_fn:
            speak_fn(result)
        return result

    # ── Memory stats ──────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "memory stats", "how much do you remember",
        "conversation stats", "how many conversations",
        "how long have we talked"
    ]):
        stats = get_conversation_stats()
        msg = (
            f"I've saved {stats['total_messages']} messages across "
            f"{stats['total_days']} days together. "
            f"We've been talking since {stats['first_date'] or 'recently'}. "
            f"That's {stats['user_messages']} things you've told me."
        )
        if speak_fn:
            speak_fn(msg)
        return msg

    # ── Goals check ───────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "my goals", "goals i mentioned",
        "what goals did i set", "goals i talked about"
    ]):
        profile = load_profile()
        goals   = profile.get("stated_goals", [])
        if not goals:
            return "You haven't mentioned any specific goals yet."
        lines = []
        for g in goals[-5:]:
            if isinstance(g, dict):
                lines.append(f"• {g['goal']} (mentioned {g['date']})")
            else:
                lines.append(f"• {g}")
        result = "Goals you've mentioned:\n" + "\n".join(lines)
        if speak_fn:
            speak_fn(result)
        return result

    return None