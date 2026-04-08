# commands/mj_agent.py
# MJ — Full AI Agent Module
# Screen Awareness, Internet, Email, Multi-step Tasks, Memory, Dev Tools

import os
import re
import time
import json
import subprocess
import threading
import webbrowser
from datetime import datetime, timedelta

HOME         = os.path.expanduser("~")
MEMORY_FILE  = os.path.join(HOME, ".mj_memory.json")
TASKS_FILE   = os.path.join(HOME, ".mj_tasks.json")
REMINDERS_FILE = os.path.join(HOME, ".mj_reminders.json")


# ══════════════════════════════════════════════════════════════════════════════
#  👁️  SCREEN AWARENESS — MJ sees your screen
# ══════════════════════════════════════════════════════════════════════════════

def capture_screen():
    """Take a screenshot and return the path."""
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = f"/tmp/mj_screen_{ts}.png"
    result = subprocess.run(
        ["gnome-screenshot", "-f", path],
        capture_output=True
    )
    if result.returncode != 0:
        # Fallback: scrot
        subprocess.run(["scrot", path], capture_output=True)
    return path if os.path.exists(path) else None


def read_screen(ask_ai_fn, question="What do you see on the screen?"):
    """
    Capture screen → encode as base64 → send to Ollama vision model.
    Falls back to reading clipboard text if vision not available.
    """
    import base64

    screen_path = capture_screen()
    if not screen_path:
        return "Could not capture screen."

    try:
        with open(screen_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        # Try Ollama vision (llava model)
        import ollama
        response = ollama.chat(
            model="llava",
            messages=[{
                "role": "user",
                "content": question,
                "images": [img_b64]
            }]
        )
        return response["message"]["content"]
    except Exception:
        # Fallback: use tesseract OCR to read text from screen
        try:
            result = subprocess.run(
                ["tesseract", screen_path, "stdout"],
                capture_output=True, text=True
            )
            text = result.stdout.strip()
            if text:
                return f"I can read this on your screen: {text[:400]}"
            return "Screen captured but I couldn't read the text. Try installing tesseract."
        except FileNotFoundError:
            return "Install tesseract for screen reading: sudo apt install tesseract-ocr"


def read_terminal_error(ask_ai_fn):
    """Read last terminal error from screen and explain it."""
    screen_text = read_screen(ask_ai_fn, "Read any error messages or code you see.")
    if not screen_text or "couldn't read" in screen_text:
        return screen_text

    explanation = ask_ai_fn(
        f"This is what's on the screen: {screen_text}\n"
        f"If there's an error, explain it simply and tell me how to fix it. "
        f"Keep it short and clear.",
        use_history=False
    )
    return explanation


# ══════════════════════════════════════════════════════════════════════════════
#  🌐  REAL INTERNET — news, weather, stocks
# ══════════════════════════════════════════════════════════════════════════════

def _get_current_city():
    """Auto-detect user's city using IP geolocation — no API key needed."""
    try:
        import urllib.request, json as _json
        resp = urllib.request.urlopen("https://ipapi.co/json/", timeout=5)
        data = _json.loads(resp.read())
        city = data.get("city", "Pune")
        print(f"[Location detected]: {city}")
        return city
    except Exception:
        return "Pune"  # fallback to Pune


def get_weather(city="Pune"):
    """Get current weather using wttr.in — returns natural spoken sentence."""
    try:
        # format=j1 gives JSON with full details
        import json as _json, urllib.request as _req
        url  = f"https://wttr.in/{city}?format=j1"
        req  = _req.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        resp = _req.urlopen(req, timeout=8)
        data = _json.loads(resp.read())

        current  = data["current_condition"][0]
        temp_c   = current["temp_C"]
        feels    = current["FeelsLikeC"]
        desc     = current["weatherDesc"][0]["value"]
        humidity = current["humidity"]

        # Natural spoken sentence — no symbols, no colons
        return (
            f"It is {desc} in {city} right now. "
            f"Temperature is {temp_c} degrees celsius, "
            f"feels like {feels} degrees. "
            f"Humidity is {humidity} percent."
        )

    except Exception:
        # Fallback to simple format
        try:
            result = subprocess.run(
                ["curl", "-s", f"wttr.in/{city}?format=%C+%t+feels+like+%f"],
                capture_output=True, text=True, timeout=8
            )
            w = result.stdout.strip()
            if w:
                return f"Weather in {city} — {w}"
        except Exception:
            pass
        return f"Could not fetch weather for {city} right now."


def get_news(topic="India", count=3):
    """Get latest news headlines using RSS feed — no API key."""
    try:
        import urllib.request
        import xml.etree.ElementTree as ET

        feeds = {
            "india":    "https://feeds.feedburner.com/ndtvnews-india-news",
            "tech":     "https://feeds.feedburner.com/ndtvnews-tech",
            "world":    "https://feeds.feedburner.com/ndtvnews-world-news",
            "sports":   "https://feeds.feedburner.com/ndtvnews-sports",
            "general":  "https://timesofindia.indiatimes.com/rssfeedstopstories.cms",
        }

        key   = topic.lower()
        url   = feeds.get(key, feeds["general"])
        req   = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        resp  = urllib.request.urlopen(req, timeout=8)
        tree  = ET.parse(resp)
        root  = tree.getroot()

        items = root.findall(".//item")[:count]
        if not items:
            return f"No news found for {topic}."

        headlines = []
        for item in items:
            title = item.find("title")
            if title is not None and title.text:
                headlines.append(title.text.strip())

        result = f"Latest {topic} news: " + ". Next: ".join(headlines)
        return result

    except Exception as e:
        return f"Could not fetch news: {e}"


def get_stock_price(symbol):
    """Get stock price using Yahoo Finance (no API key)."""
    try:
        import urllib.request
        import json as _json

        symbol = symbol.upper().strip()
        # Add .NS for NSE India stocks if no exchange suffix
        if "." not in symbol:
            symbol_nse = symbol + ".NS"
        else:
            symbol_nse = symbol

        url = (
            f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol_nse}"
            f"?interval=1d&range=1d"
        )
        req  = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        resp = urllib.request.urlopen(req, timeout=8)
        data = _json.loads(resp.read())

        meta  = data["chart"]["result"][0]["meta"]
        price = meta.get("regularMarketPrice", "N/A")
        prev  = meta.get("previousClose", price)
        curr  = meta.get("currency", "INR")
        name  = meta.get("shortName", symbol)
        change = ((price - prev) / prev * 100) if prev else 0
        direction = "up" if change >= 0 else "down"

        return (
            f"{name} is at {curr} {price:.2f}, "
            f"{direction} {abs(change):.2f}% today."
        )
    except Exception as e:
        return f"Could not fetch stock price for {symbol}: {e}"


def search_web(query, ask_ai_fn):
    """Search DuckDuckGo and summarise results."""
    try:
        import urllib.request
        import urllib.parse

        encoded = urllib.parse.quote(query)
        url     = f"https://html.duckduckgo.com/html/?q={encoded}"
        req     = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        resp    = urllib.request.urlopen(req, timeout=8)
        html    = resp.read().decode("utf-8", errors="ignore")

        # Extract result snippets
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html)
        snippets = [re.sub(r'<[^>]+>', '', s).strip() for s in snippets[:4]]

        if not snippets:
            return f"No results found for: {query}"

        combined = " | ".join(snippets)
        summary  = ask_ai_fn(
            f"Summarise this search result for '{query}' in 2 sentences max, "
            f"speak naturally: {combined}",
            use_history=False
        )
        return summary

    except Exception as e:
        return f"Web search failed: {e}"


# ══════════════════════════════════════════════════════════════════════════════
#  📧  EMAIL & CALENDAR — Gmail + reminders
# ══════════════════════════════════════════════════════════════════════════════

# ── Reminders (no API needed — local file based) ──────────────────────────────

def load_reminders():
    if os.path.exists(REMINDERS_FILE):
        try:
            with open(REMINDERS_FILE) as f:
                return json.load(f)
        except:
            pass
    return []


def save_reminders(reminders):
    with open(REMINDERS_FILE, "w") as f:
        json.dump(reminders, f, indent=2)


def add_reminder(text, minutes=None, at_time=None):
    """
    Add a reminder.
    'remind me in 30 minutes to drink water'
    'remind me at 6pm to call mom'
    """
    reminders = load_reminders()

    if minutes:
        trigger = (datetime.now() + timedelta(minutes=minutes)).isoformat()
    elif at_time:
        # Parse "6pm", "18:00", "6:30pm" etc.
        trigger = _parse_time_str(at_time)
    else:
        trigger = (datetime.now() + timedelta(minutes=30)).isoformat()

    reminder = {
        "text":    text,
        "trigger": trigger,
        "done":    False
    }
    reminders.append(reminder)
    save_reminders(reminders)

    time_str = trigger.split("T")[1][:5] if "T" in trigger else trigger
    return f"Got it! I'll remind you to {text} at {time_str}."


def _parse_time_str(time_str):
    """Convert '6pm', '18:00', '6:30pm' to today's ISO datetime."""
    time_str = time_str.strip().lower()
    now       = datetime.now()

    try:
        # "6pm" or "6am"
        m = re.match(r"(\d+)(am|pm)", time_str)
        if m:
            hour = int(m.group(1))
            if m.group(2) == "pm" and hour != 12:
                hour += 12
            elif m.group(2) == "am" and hour == 12:
                hour = 0
            target = now.replace(hour=hour, minute=0, second=0, microsecond=0)
            if target < now:
                target += timedelta(days=1)
            return target.isoformat()

        # "6:30pm"
        m = re.match(r"(\d+):(\d+)(am|pm)?", time_str)
        if m:
            hour   = int(m.group(1))
            minute = int(m.group(2))
            if m.group(3) == "pm" and hour != 12:
                hour += 12
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if target < now:
                target += timedelta(days=1)
            return target.isoformat()
    except:
        pass

    # Default: 30 min from now
    return (now + timedelta(minutes=30)).isoformat()


def start_reminder_monitor(speak_fn):
    """Background thread that fires reminders at the right time."""
    def _loop():
        while True:
            try:
                reminders = load_reminders()
                now       = datetime.now()
                changed   = False

                for r in reminders:
                    if r["done"]:
                        continue
                    trigger = datetime.fromisoformat(r["trigger"])
                    if now >= trigger:
                        speak_fn(f"Hey Ankit! Reminder: {r['text']}")
                        r["done"] = True
                        changed   = True

                if changed:
                    save_reminders(reminders)

            except Exception:
                pass
            time.sleep(30)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()


def list_reminders():
    reminders = [r for r in load_reminders() if not r["done"]]
    if not reminders:
        return "You have no pending reminders."
    items = []
    for r in reminders:
        t = r["trigger"].split("T")[1][:5] if "T" in r["trigger"] else r["trigger"]
        items.append(f"{r['text']} at {t}")
    return "Your reminders: " + ", and ".join(items)


def clear_reminders():
    save_reminders([])
    return "All reminders cleared."


# ══════════════════════════════════════════════════════════════════════════════
#  🤖  MULTI-STEP AGENT TASKS
# ══════════════════════════════════════════════════════════════════════════════

# Task queue — stores pending steps
_task_queue  = []
_task_lock   = threading.Lock()


def queue_task(steps, speak_fn, ask_ai_fn):
    """
    Queue a list of steps and execute them in order.
    Each step is a string command MJ will execute.
    Example: ['open browser', 'search python jobs pune', 'search django jobs pune']
    """
    def _run():
        for i, step in enumerate(steps, 1):
            speak_fn(f"Step {i}: {step}")
            time.sleep(0.5)
            # Re-use the same execute pipeline
            from commands.system_tasks import execute_command
            from commands.mj_agent import handle_agent_command
            result = execute_command(step, speak_fn=speak_fn, ask_ai_fn=ask_ai_fn)
            if not result:
                result = handle_agent_command(step, speak_fn=speak_fn, ask_ai_fn=ask_ai_fn)
            if not result:
                result = ask_ai_fn(step, use_history=False)
            speak_fn(result or "Done.")
            time.sleep(1.5)
        speak_fn("All done! I finished all the steps.")

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    return f"Got it! I'll do {len(steps)} steps for you now."


def parse_multi_step_command(command, ask_ai_fn):
    """
    Parse commands like:
    'research Python jobs in Pune and open top 3 results'
    'search lo-fi music and play the first one'
    'open youtube and search guitar tutorials and play first'
    Returns list of steps or None.
    """
    c = command.lower()

    # "X and then Y and then Z"
    if " and then " in c or (" and " in c and c.count(" and ") >= 2):
        # Ask AI to break it into steps
        steps_raw = ask_ai_fn(
            f"Break this task into simple steps MJ can execute one by one. "
            f"Return ONLY a numbered list, each step on new line, max 5 steps: {command}",
            use_history=False
        )
        steps = []
        for line in steps_raw.split("\n"):
            line = re.sub(r"^\d+[\.\)]\s*", "", line).strip()
            if line and len(line) > 3:
                steps.append(line)
        return steps if len(steps) >= 2 else None

    return None


# ══════════════════════════════════════════════════════════════════════════════
#  💬  BETTER MEMORY & FOLLOW-UP CONVERSATIONS
# ══════════════════════════════════════════════════════════════════════════════

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"notes": [], "mood_history": [], "last_seen": None, "follow_ups": []}


def save_memory(memory):
    with open(MEMORY_FILE, "w") as f:
        json.dump(memory, f, indent=2)


def add_follow_up(topic, context):
    """Store something MJ should follow up on next session."""
    memory = load_memory()
    if "follow_ups" not in memory:
        memory["follow_ups"] = []
    memory["follow_ups"].append({
        "topic":   topic,
        "context": context,
        "date":    datetime.now().strftime("%Y-%m-%d"),
        "asked":   False
    })
    memory["follow_ups"] = memory["follow_ups"][-10:]
    save_memory(memory)


def get_pending_follow_ups():
    """Return follow-up questions MJ hasn't asked yet."""
    memory = load_memory()
    pending = [f for f in memory.get("follow_ups", []) if not f["asked"]]
    return pending


def mark_follow_up_asked(index):
    memory = load_memory()
    follow_ups = memory.get("follow_ups", [])
    pending = [f for f in follow_ups if not f["asked"]]
    if index < len(pending):
        pending[index]["asked"] = True
    save_memory(memory)


def get_session_greeting(speak_fn):
    """
    On startup, MJ checks for pending follow-ups and asks about them.
    E.g. 'Yesterday you said you had an exam — how did it go?'
    """
    pending = get_pending_follow_ups()
    if pending:
        f  = pending[0]
        days_ago = (datetime.now() - datetime.fromisoformat(f["date"] + "T00:00:00")).days
        when = "yesterday" if days_ago <= 1 else f"{days_ago} days ago"
        msg  = f"Hey, {when} you mentioned {f['topic']}. How did it go?"
        mark_follow_up_asked(0)
        speak_fn(msg)


# ── Auto-detect follow-up worthy moments in conversation ──────────────────────

FOLLOW_UP_TRIGGERS = [
    (r"(exam|test|interview|presentation|meeting|date)\s+(tomorrow|today|soon|this week)",
     lambda m: f"your {m.group(1)}"),
    (r"i (have|got|have a)\s+(exam|test|interview|job|date)",
     lambda m: f"your {m.group(2)}"),
    (r"trying to\s+(\w+\s?\w+)",
     lambda m: f"trying to {m.group(1)}"),
]

def check_for_follow_up_worthy(text):
    """Detect if user said something MJ should follow up on."""
    for pattern, label_fn in FOLLOW_UP_TRIGGERS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            topic = label_fn(m)
            add_follow_up(topic, text)
            return True
    return False


# ══════════════════════════════════════════════════════════════════════════════
#  🔧  DEVELOPER TOOLS — git, run code, fix errors
# ══════════════════════════════════════════════════════════════════════════════

DEV_PROJECT_DIR = os.path.join(HOME, "Desktop", "ai_friend")  # default project

def _find_project_dir():
    """Find the most recently modified project directory."""
    candidates = [
        os.path.join(HOME, "Desktop"),
        os.path.join(HOME, "Projects"),
        os.path.join(HOME, "dev"),
    ]
    for base in candidates:
        if os.path.exists(base):
            return base
    return HOME


def run_python_file(filename, location=None):
    """Run a Python file by voice."""
    if location:
        path = os.path.join(location, filename)
    else:
        # Search Desktop first
        path = os.path.join(HOME, "Desktop", filename)
        if not os.path.exists(path):
            path = os.path.join(HOME, filename)

    if not os.path.exists(path):
        return f"File '{filename}' not found."

    try:
        result = subprocess.run(
            ["python3", path],
            capture_output=True, text=True, timeout=30,
            cwd=os.path.dirname(path)
        )
        output = result.stdout.strip() or result.stderr.strip()
        if result.returncode == 0:
            return f"Ran {filename}. Output: {output[:200] if output else 'No output.'}"
        else:
            return f"Error in {filename}: {output[:200]}"
    except subprocess.TimeoutExpired:
        return f"{filename} timed out after 30 seconds."
    except Exception as e:
        return f"Could not run {filename}: {e}"


def git_command(action, message=None):
    """
    Run common git commands by voice.
    'git status', 'git push', 'commit with message fix bug'
    """
    # Find git repo — check current dir, Desktop, Projects
    repo_dirs = [
        os.getcwd(),
        os.path.join(HOME, "Desktop", "ai_friend"),
        os.path.join(HOME, "Projects"),
        HOME,
    ]
    repo_dir = None
    for d in repo_dirs:
        if os.path.exists(os.path.join(d, ".git")):
            repo_dir = d
            break

    if not repo_dir:
        return "No git repository found. Initialize one with 'git init'."

    cmd_map = {
        "status":  ["git", "status", "--short"],
        "push":    ["git", "push"],
        "pull":    ["git", "pull"],
        "log":     ["git", "log", "--oneline", "-5"],
        "diff":    ["git", "diff", "--stat"],
        "stash":   ["git", "stash"],
        "unstash": ["git", "stash", "pop"],
    }

    if action == "commit":
        msg = message or f"Auto-commit by MJ {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        cmds = [
            ["git", "add", "."],
            ["git", "commit", "-m", msg],
        ]
        outputs = []
        for c in cmds:
            r = subprocess.run(c, capture_output=True, text=True, cwd=repo_dir)
            outputs.append(r.stdout.strip() or r.stderr.strip())
        return f"Committed: {msg}. " + " | ".join(o for o in outputs if o)

    elif action in cmd_map:
        r = subprocess.run(
            cmd_map[action], capture_output=True,
            text=True, cwd=repo_dir, timeout=15
        )
        output = r.stdout.strip() or r.stderr.strip()
        return f"Git {action}: {output[:300] if output else 'Done.'}"

    return f"Unknown git action: {action}"


def explain_error(error_text, ask_ai_fn):
    """Explain an error message in simple terms."""
    return ask_ai_fn(
        f"Explain this error simply and tell me how to fix it in 2-3 sentences. "
        f"No markdown, speak naturally: {error_text}",
        use_history=False
    )


def fix_python_file(filename, ask_ai_fn):
    """Read a Python file, find errors, fix them using AI."""
    path = os.path.join(HOME, "Desktop", filename)
    if not os.path.exists(path):
        return f"File '{filename}' not found on Desktop."

    # First run it to get the error
    result = subprocess.run(
        ["python3", path], capture_output=True, text=True, timeout=10
    )
    if result.returncode == 0:
        return f"{filename} runs fine — no errors found!"

    error = result.stderr.strip()

    # Read the file
    with open(path) as f:
        code = f.read()

    # Ask AI to fix it
    fixed = ask_ai_fn(
        f"Fix this Python code. Return ONLY the corrected code, nothing else.\n"
        f"Error: {error}\n\nCode:\n{code}",
        use_history=False
    )

    # Save fixed version
    backup = path + ".bak"
    os.rename(path, backup)
    with open(path, "w") as f:
        f.write(fixed)

    return f"Fixed {filename}! Original backed up as {filename}.bak. Error was: {error[:100]}"


def install_package(package_name):
    """Install a Python package by voice."""
    result = subprocess.run(
        ["pip", "install", package_name, "--break-system-packages"],
        capture_output=True, text=True, timeout=60
    )
    if result.returncode == 0:
        return f"Installed {package_name} successfully."
    return f"Failed to install {package_name}: {result.stderr.strip()[:100]}"


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_agent_command(command, speak_fn=None, ask_ai_fn=None):
    """
    Route all AI agent commands.
    Returns response string or None if not an agent command.
    """
    c = command.lower().strip()

    # ── Screen awareness ──────────────────────────────────────────────────────
    if any(p in c for p in [
        "what's on my screen", "what is on my screen",
        "read my screen", "see my screen", "look at my screen",
        "what do you see", "describe my screen"
    ]):
        if ask_ai_fn:
            return read_screen(ask_ai_fn, command)
        return "AI function not connected."

    elif any(p in c for p in [
        "read the error", "explain this error", "what's this error",
        "read terminal", "explain terminal"
    ]):
        if ask_ai_fn:
            return read_terminal_error(ask_ai_fn)

    # ── Weather ───────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "weather", "temperature outside", "should i carry umbrella",
        "how's the weather", "what's the weather", "will it rain"
    ]):
        # Handle "my current location", "my location", "here", "current location"
        if any(p in c for p in [
            "my location", "current location", "my current", "here", "nearby"
        ]):
            # Auto-detect city using IP geolocation (no API key needed)
            city = _get_current_city()
        else:
            city_match = re.search(
                r"(?:weather\s+in|weather\s+at|in\s+city\s+|in)\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)",
                command, re.IGNORECASE
            )
            if city_match:
                city = city_match.group(1).strip().title()
                # Reject common false matches
                if city.lower() in ["my", "the", "a", "an", "this", "that", "i"]:
                    city = _get_current_city()
            else:
                city = "Pune"
        return get_weather(city)

    # ── News ──────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "news", "headlines", "what happened", "latest news",
        "what's happening", "today's news"
    ]):
        for topic in ["tech", "sports", "world", "india"]:
            if topic in c:
                return get_news(topic)
        return get_news("india")

    # ── Stocks ────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "stock price", "share price", "stock of", "price of",
        "how is reliance", "nifty", "sensex", "market"
    ]):
        stock_match = re.search(
            r"(?:stock|share|price\s+of|check)\s+(?:of\s+)?([a-zA-Z]+)", c
        )
        if stock_match:
            return get_stock_price(stock_match.group(1))
        # Common ones
        if "nifty" in c:
            return get_stock_price("^NSEI")
        if "sensex" in c:
            return get_stock_price("^BSESN")
        return "Please say the company name, like 'stock price of Reliance'."

    # ── Web search ────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "search online", "look up", "find online",
        "search web", "google for", "search internet"
    ]):
        query = c
        for prefix in ["search online", "look up", "find online",
                        "search web", "google for", "search internet"]:
            query = query.replace(prefix, "").strip()
        if query and ask_ai_fn:
            return search_web(query, ask_ai_fn)

    # ── Reminders ─────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "remind me", "set a reminder", "reminder for",
        "remind me at", "remind me in"
    ]):
        # ── "remind me in X minutes/hours to TASK" ────────────────────────
        m = re.search(
            r"remind\s+me\s+in\s+(\d+)\s+(minutes?|mins?|hours?|hrs?)\s+(?:to\s+|that\s+)?(.+)",
            c, re.IGNORECASE
        )
        if m:
            amount = int(m.group(1))
            unit   = m.group(2).lower()
            task   = m.group(3).strip()
            mins   = amount * 60 if "hour" in unit or "hr" in unit else amount
            return add_reminder(task, minutes=mins)

        # ── "remind me at 6pm to TASK" ────────────────────────────────────
        m = re.search(
            r"remind\s+me\s+at\s+([\d:]+\s*(?:am|pm)?)\s+(?:to\s+|that\s+|about\s+)?(.+)",
            c, re.IGNORECASE
        )
        if m:
            return add_reminder(m.group(2).strip(), at_time=m.group(1).strip())

        # ── "remind me to TASK" — default 30 min ─────────────────────────
        m = re.search(r"remind\s+me\s+(?:to\s+|that\s+|about\s+)?(.+)", c, re.IGNORECASE)
        if m:
            task = m.group(1).strip()
            # Don't accidentally grab "remind me in..." (already handled above)
            if not task.startswith("in "):
                return add_reminder(task, minutes=30)

    elif any(p in c for p in ["my reminders", "list reminders", "what are my reminders"]):
        return list_reminders()

    elif "clear reminders" in c or "delete reminders" in c:
        return clear_reminders()

    # ── Multi-step tasks ──────────────────────────────────────────────────────
    elif (" and then " in c or c.count(" and ") >= 2) and ask_ai_fn and speak_fn:
        steps = parse_multi_step_command(command, ask_ai_fn)
        if steps:
            return queue_task(steps, speak_fn, ask_ai_fn)

    # ── Git ───────────────────────────────────────────────────────────────────
    elif "git status" in c or "git check" in c:
        return git_command("status")

    elif "git push" in c or "push code" in c or "push to github" in c:
        return git_command("push")

    elif "git pull" in c or "pull latest" in c:
        return git_command("pull")

    elif "git log" in c or "git history" in c:
        return git_command("log")

    elif any(p in c for p in ["git commit", "commit code", "commit changes", "commit my code"]):
        msg_match = re.search(r"(?:commit|message)\s+(?:with\s+message\s+|saying\s+)?['\"]?(.+)['\"]?", c)
        msg = msg_match.group(1).strip() if msg_match else None
        return git_command("commit", message=msg)

    # ── Run Python file ───────────────────────────────────────────────────────
    elif any(p in c for p in ["run file", "run python", "execute file", "run script"]):
        file_match = re.search(r"(?:run|execute)\s+(?:file\s+|python\s+|script\s+)?([a-zA-Z0-9_\-\.]+\.py)", c)
        if file_match:
            return run_python_file(file_match.group(1))
        return "Please say the filename, like 'run file main.py'."

    # ── Fix Python file ───────────────────────────────────────────────────────
    elif any(p in c for p in ["fix file", "fix my code", "fix this file", "debug file"]):
        if ask_ai_fn:
            file_match = re.search(r"([a-zA-Z0-9_\-\.]+\.py)", c)
            if file_match:
                return fix_python_file(file_match.group(1), ask_ai_fn)
        return "Please say the filename, like 'fix file main.py'."

    # ── Install package ───────────────────────────────────────────────────────
    elif any(p in c for p in ["install package", "pip install", "install library", "install module"]):
        pkg_match = re.search(r"install\s+(?:package\s+|library\s+|module\s+)?(\w[\w\-\.]+)", c)
        if pkg_match:
            return install_package(pkg_match.group(1))
        return "Please say the package name, like 'install package requests'."

    # ── Explain error ─────────────────────────────────────────────────────────
    elif any(p in c for p in ["explain error", "what does this error mean", "fix this error"]):
        if ask_ai_fn:
            # Get error from clipboard
            clip = subprocess.run(
                ["xclip", "-selection", "clipboard", "-o"],
                capture_output=True, text=True
            )
            error_text = clip.stdout.strip()
            if error_text:
                return explain_error(error_text, ask_ai_fn)
            return "Copy the error text first, then say 'explain error'."

    return None