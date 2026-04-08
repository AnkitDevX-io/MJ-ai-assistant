# commands/mj_powers.py
# MJ — Full Laptop Control Module
# Terminal, Files, Browser, Camera, Clipboard, Notifications, Alerts, Code Writer

import os
import re
import time
import subprocess
import threading
import shutil
import webbrowser
from datetime import datetime

HOME = os.path.expanduser("~")

# ══════════════════════════════════════════════════════════════════════════════
#  🖥️  TERMINAL — run any shell command by voice
# ══════════════════════════════════════════════════════════════════════════════

# Commands that are too dangerous to run — safety blacklist
BLOCKED_COMMANDS = [
    "rm -rf /", "rm -rf ~", "mkfs", "dd if=",
    ":(){ :|:& };:", "chmod -R 777 /", "shutdown", "reboot",
    "> /dev/sda", "format"
]

def run_terminal_command(command_text):
    """
    Run a shell command by voice.
    Example: 'run command ls desktop' → runs 'ls ~/Desktop'
    """
    # Extract the actual shell command
    cmd = command_text
    for prefix in [
        "run command", "run terminal command", "terminal run",
        "execute command", "run in terminal", "run shell"
    ]:
        cmd = cmd.replace(prefix, "").strip()

    if not cmd:
        return "Please tell me what command to run."

    # Safety check
    for blocked in BLOCKED_COMMANDS:
        if blocked in cmd:
            return f"I can't run that command — it's too dangerous. I'm protecting your system."

    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True,
            text=True, timeout=10, cwd=HOME
        )
        output = result.stdout.strip() or result.stderr.strip()
        if output:
            # Trim long outputs for speaking
            lines = output.split("\n")
            if len(lines) > 5:
                output = "\n".join(lines[:5]) + f"\n... and {len(lines)-5} more lines."
            return f"Done. Output: {output}"
        return f"Command ran successfully with no output."
    except subprocess.TimeoutExpired:
        return "Command timed out after 10 seconds."
    except Exception as e:
        return f"Terminal error: {e}"


# ══════════════════════════════════════════════════════════════════════════════
#  📁  FILE MANAGER — read, move, delete, rename files/folders
# ══════════════════════════════════════════════════════════════════════════════

LOCATION_MAP = {
    "desktop":   os.path.join(HOME, "Desktop"),
    "documents": os.path.join(HOME, "Documents"),
    "downloads": os.path.join(HOME, "Downloads"),
    "pictures":  os.path.join(HOME, "Pictures"),
    "videos":    os.path.join(HOME, "Videos"),
    "music":     os.path.join(HOME, "Music"),
    "home":      HOME,
    "projects":  os.path.join(HOME, "Projects"),
    "temp":      "/tmp",
}

def resolve_location(text):
    text = text.lower().strip()
    for key, path in LOCATION_MAP.items():
        if key in text:
            return path
    return LOCATION_MAP["desktop"]

def list_directory(location="desktop"):
    path = resolve_location(location)
    if not os.path.exists(path):
        return f"Folder not found: {path}"
    items = os.listdir(path)
    if not items:
        return f"{path} is empty."
    folders = [i for i in items if os.path.isdir(os.path.join(path, i))]
    files   = [i for i in items if os.path.isfile(os.path.join(path, i))]
    reply = f"In {os.path.basename(path)}: "
    if folders:
        reply += f"{len(folders)} folders: {', '.join(folders[:6])}. "
    if files:
        reply += f"{len(files)} files: {', '.join(files[:6])}."
    return reply

def move_file(filename, from_loc, to_loc):
    src_dir = resolve_location(from_loc)
    dst_dir = resolve_location(to_loc)
    src = os.path.join(src_dir, filename)
    if not os.path.exists(src):
        return f"File '{filename}' not found in {from_loc}."
    os.makedirs(dst_dir, exist_ok=True)
    shutil.move(src, os.path.join(dst_dir, filename))
    return f"Moved '{filename}' from {from_loc} to {to_loc}."

def delete_file(filename, location="desktop"):
    path = os.path.join(resolve_location(location), filename)
    if not os.path.exists(path):
        return f"'{filename}' not found in {location}."
    if os.path.isdir(path):
        shutil.rmtree(path)
    else:
        os.remove(path)
    return f"Deleted '{filename}' from {location}."

def rename_file(old_name, new_name, location="desktop"):
    base = resolve_location(location)
    old_path = os.path.join(base, old_name)
    new_path = os.path.join(base, new_name)
    if not os.path.exists(old_path):
        return f"'{old_name}' not found."
    os.rename(old_path, new_path)
    return f"Renamed '{old_name}' to '{new_name}'."

def read_file_content(filename, location="desktop"):
    path = os.path.join(resolve_location(location), filename)
    if not os.path.exists(path):
        return f"File '{filename}' not found."
    try:
        with open(path, "r") as f:
            content = f.read()
        lines = content.split("\n")
        if len(lines) > 10:
            return f"File has {len(lines)} lines. First 5: " + " | ".join(lines[:5])
        return f"Content of {filename}: {content[:300]}"
    except:
        return f"Cannot read '{filename}' — it may be a binary file."


# ══════════════════════════════════════════════════════════════════════════════
#  📋  CLIPBOARD — read/write
# ══════════════════════════════════════════════════════════════════════════════

def read_clipboard():
    try:
        result = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            capture_output=True, text=True
        )
        content = result.stdout.strip()
        if not content:
            result = subprocess.run(
                ["xsel", "--clipboard", "--output"],
                capture_output=True, text=True
            )
            content = result.stdout.strip()
        return f"Clipboard contains: {content[:200]}" if content else "Clipboard is empty."
    except:
        return "Clipboard tool not found. Install xclip: sudo apt install xclip"

def write_clipboard(text):
    try:
        subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=text, text=True
        )
        return f"Copied to clipboard: {text[:50]}"
    except:
        try:
            subprocess.run(["xsel", "--clipboard", "--input"], input=text, text=True)
            return f"Copied to clipboard."
        except:
            return "Could not write to clipboard. Install xclip."


# ══════════════════════════════════════════════════════════════════════════════
#  📸  CAMERA — take photo
# ══════════════════════════════════════════════════════════════════════════════

def take_photo(save_path=None):
    if save_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = os.path.join(HOME, "Pictures", f"mj_photo_{timestamp}.jpg")

    os.makedirs(os.path.dirname(save_path), exist_ok=True)

    # Try fswebcam first, then cheese
    try:
        result = subprocess.run(
            ["fswebcam", "-r", "1280x720", "--no-banner", save_path],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0 and os.path.exists(save_path):
            return f"Photo taken and saved to {save_path}"
    except FileNotFoundError:
        pass

    # Fallback: open cheese camera app
    try:
        subprocess.Popen(["cheese"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "Opened camera app for you."
    except:
        return "Camera not available. Install fswebcam: sudo apt install fswebcam"


# ══════════════════════════════════════════════════════════════════════════════
#  🌐  BROWSER CONTROL
# ══════════════════════════════════════════════════════════════════════════════

def open_new_tab(url):
    """Open a URL in a new browser tab."""
    webbrowser.open_new_tab(url)
    return f"Opened {url} in browser."

def close_browser_tab():
    """Close the current browser tab using keyboard shortcut."""
    try:
        import pyautogui
        pyautogui.hotkey('ctrl', 'w')
        return "Closed the current tab."
    except ImportError:
        return "pyautogui not installed."

def search_in_browser(query):
    url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
    webbrowser.open(url)
    return f"Searching for: {query}"


# ══════════════════════════════════════════════════════════════════════════════
#  💡  BRIGHTNESS & NIGHT MODE
# ══════════════════════════════════════════════════════════════════════════════

def set_brightness(level):
    """Set brightness 0-100."""
    level = max(5, min(100, int(level)))
    try:
        subprocess.run(
            ["brightnessctl", "set", f"{level}%"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return f"Brightness set to {level}%."
    except:
        # Fallback using xrandr
        factor = level / 100
        subprocess.run(
            ["xrandr", "--output", "eDP-1", "--brightness", str(factor)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return f"Brightness set to {level}%."

def enable_night_mode():
    """Warm/red-shifted screen — easier on eyes at night."""
    try:
        subprocess.Popen(
            ["redshift", "-O", "3500"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return "Night mode on. Screen is now warmer to protect your eyes."
    except:
        # Fallback using xrandr gamma
        subprocess.run(
            ["xrandr", "--output", "eDP-1", "--gamma", "1.0:0.7:0.4"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return "Night mode on."

def disable_night_mode():
    try:
        subprocess.run(["redshift", "-x"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(
            ["xrandr", "--output", "eDP-1", "--gamma", "1.0:1.0:1.0"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return "Night mode off. Normal screen colours restored."
    except:
        return "Night mode disabled."


# ══════════════════════════════════════════════════════════════════════════════
#  🔔  DESKTOP NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════

def send_notification(title, message, urgency="normal"):
    """Send a desktop notification bubble from MJ."""
    try:
        subprocess.Popen(
            ["notify-send", "-u", urgency, title, message],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    except:
        pass  # Silent fail — notification is bonus feature


def mj_notify(message):
    """MJ sends herself a desktop notification."""
    send_notification("MJ 🕷️", message)
    return f"Notification sent: {message}"


# ══════════════════════════════════════════════════════════════════════════════
#  📊  REAL-TIME CPU/RAM ALERTS — background monitor thread
# ══════════════════════════════════════════════════════════════════════════════

_monitor_active = False
_monitor_thread = None

def _monitor_loop(speak_fn, cpu_limit=85, ram_limit=85, temp_limit=80):
    """Background thread — alerts Ankit if CPU/RAM/temp cross limits."""
    global _monitor_active
    import time as t

    last_alert_time = 0
    ALERT_COOLDOWN  = 120  # seconds between alerts so MJ doesn't spam

    while _monitor_active:
        try:
            import psutil
            alerts = []

            cpu  = psutil.cpu_percent(interval=2)
            ram  = psutil.virtual_memory().percent

            if cpu > cpu_limit:
                alerts.append(f"CPU is very high at {cpu:.0f}%")

            if ram > ram_limit:
                alerts.append(f"RAM usage is at {ram:.0f}%")

            try:
                temps = psutil.sensors_temperatures()
                for name, entries in temps.items():
                    if entries and entries[0].current > temp_limit:
                        alerts.append(f"Laptop is getting hot — {entries[0].current:.0f}°C")
                        break
            except:
                pass

            now = t.time()
            if alerts and (now - last_alert_time) > ALERT_COOLDOWN:
                msg = "Hey Ankit! " + ". ".join(alerts) + ". You should check what's running."
                speak_fn(msg)
                send_notification("⚠️ MJ Alert", ". ".join(alerts), urgency="critical")
                last_alert_time = now

        except ImportError:
            break  # psutil not installed
        except Exception:
            pass

        t.sleep(30)  # check every 30 seconds

def start_system_monitor(speak_fn):
    """Start background system health monitor."""
    global _monitor_active, _monitor_thread
    if _monitor_active:
        return "Monitor is already running."
    _monitor_active = True
    _monitor_thread = threading.Thread(
        target=_monitor_loop,
        args=(speak_fn,),
        daemon=True  # dies when main program exits
    )
    _monitor_thread.start()
    return "System monitor started. I'll warn you if CPU, RAM, or temperature gets too high."

def stop_system_monitor():
    global _monitor_active
    _monitor_active = False
    return "System monitor stopped."


# ══════════════════════════════════════════════════════════════════════════════
#  📝  OPEN & WRITE TO FILES BY VOICE
# ══════════════════════════════════════════════════════════════════════════════

# Maps file type to extension
EXT_MAP = {
    "html": ".html",  "css": ".css",     "javascript": ".js",
    "js": ".js",      "python": ".py",   "py": ".py",
    "java": ".java",  "cpp": ".cpp",     "c": ".c",
    "typescript": ".ts", "ts": ".ts",   "jsx": ".jsx",
    "react": ".jsx",  "php": ".php",    "ruby": ".rb",
    "go": ".go",      "rust": ".rs",    "shell": ".sh",
    "bash": ".sh",    "sh": ".sh",      "json": ".json",
    "yaml": ".yaml",  "xml": ".xml",    "sql": ".sql",
    "markdown": ".md","md": ".md",      "text": ".txt",
    "txt": ".txt",    "vue": ".vue",    "svelte": ".svelte",
    "kotlin": ".kt",  "swift": ".swift",
}

# Boilerplate templates so MJ writes REAL starter code — not empty files
CODE_TEMPLATES = {
    ".html": """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <h1>{title}</h1>

    <script src="script.js"></script>
</body>
</html>""",

    ".py": """# {title}
# Created by MJ for Ankit
# {date}

def main():
    print("Hello from {title}!")

if __name__ == "__main__":
    main()
""",

    ".css": """/* {title} - Styles */
/* Created by MJ for Ankit */

* {{
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}}

body {{
    font-family: 'Segoe UI', sans-serif;
    background: #f5f5f5;
    color: #333;
}}
""",

    ".js": """// {title}
// Created by MJ for Ankit
// {date}

document.addEventListener('DOMContentLoaded', () => {{
    console.log('{title} loaded!');
}});
""",
}

def _resolve_filename(raw_name):
    """Convert 'register html' or 'register.html' → 'register.html'"""
    raw_name = raw_name.strip()
    if "." in raw_name:
        parts = raw_name.rsplit(".", 1)
        ext_key = parts[1].lower()
        if ext_key in EXT_MAP:
            return parts[0] + EXT_MAP[ext_key]
        return raw_name

    tokens = raw_name.split()
    if len(tokens) >= 2:
        last = tokens[-1].lower()
        if last in EXT_MAP:
            base = "_".join(tokens[:-1])
            return base + EXT_MAP[last]

    return raw_name

def write_file_by_voice(filename, location="desktop", content=None):
    """
    Create a file with starter template content.
    If content is provided (from AI code gen), use that instead.
    """
    safe_name = _resolve_filename(filename)
    ext = os.path.splitext(safe_name)[1].lower()
    folder = LOCATION_MAP.get(location.lower(), LOCATION_MAP["desktop"])
    os.makedirs(folder, exist_ok=True)
    full_path = os.path.join(folder, safe_name)

    if content is None:
        # Use template
        template = CODE_TEMPLATES.get(ext, "# {title}\n# Created by MJ\n")
        title = os.path.splitext(safe_name)[0].replace("_", " ").title()
        content = template.format(
            title=title,
            date=datetime.now().strftime("%Y-%m-%d")
        )

    with open(full_path, "w") as f:
        f.write(content)

    print(f"📄 File written: {full_path}")
    return full_path


def open_file_in_editor(full_path, editor="vscode"):
    """Open a file in VS Code or fallback editor."""
    editors = {
        "vscode": ["code", full_path],
        "gedit":  ["gedit", full_path],
        "nano":   ["gnome-terminal", "--", "nano", full_path],
    }
    cmd = editors.get(editor, editors["vscode"])
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except FileNotFoundError:
        # Try fallbacks
        for e in ["gedit", "mousepad", "xed"]:
            try:
                subprocess.Popen([e, full_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except:
                continue
    return False


def generate_and_open_code(prompt, ask_ai_fn):
    """
    MJ generates full working code using AI + writes to file + opens in VS Code.
    Handles:
      'write a registration page in html css and js and save as register.html'
      'create a login form in python and save as login.py'
      'write a todo app in javascript'
    """
    prompt_lower = prompt.lower()

    # ── Detect filename from prompt ───────────────────────────────────────────
    # Look for "save as X" or "save it as X" or "name it X"
    filename = None
    save_match = re.search(
        r'(?:save\s+(?:it\s+)?as|save\s+file\s+as|name\s+it|called?|filename)\s+["\']?([\w\.\-]+)["\']?',
        prompt_lower
    )
    if save_match:
        filename = save_match.group(1).strip()

    # ── Detect language / file type ───────────────────────────────────────────
    detected_ext = ".txt"
    for lang, ext in EXT_MAP.items():
        if lang in prompt_lower:
            detected_ext = ext
            break

    # If no filename found, generate one from prompt
    if not filename:
        # Extract key noun from prompt e.g. "registration page" → "registration"
        for filler in [
            "write", "create", "generate", "make", "code", "a", "an", "the",
            "page", "app", "application", "form", "script", "file", "program",
            "in", "using", "with", "and", "save", "as", "for", "me",
            "html", "css", "js", "javascript", "python", "java"
        ]:
            prompt_lower = prompt_lower.replace(f" {filler} ", " ").replace(f"{filler} ", "")
        words = prompt_lower.strip().split()
        base_name = "_".join(words[:3]) if words else "generated"
        filename = base_name + detected_ext
    else:
        filename = _resolve_filename(filename)

    # ── Detect save location ──────────────────────────────────────────────────
    location = "desktop"
    for loc in LOCATION_MAP:
        if loc in prompt.lower():
            location = loc
            break

    # ── Ask AI to generate the code ───────────────────────────────────────────
    ai_prompt = (
        f"Write complete, working, well-commented code for: {prompt}.\n"
        f"File will be saved as: {filename}\n"
        f"Return ONLY the code — no explanations, no markdown backticks, no preamble."
    )
    code = ask_ai_fn(ai_prompt, use_history=False)

    # ── Write file ────────────────────────────────────────────────────────────
    full_path = write_file_by_voice(filename, location=location, content=code)

    # ── Open in VS Code ───────────────────────────────────────────────────────
    time.sleep(0.3)
    opened = open_file_in_editor(full_path, editor="vscode")
    editor_msg = "and opened it in VS Code" if opened else "but VS Code wasn't found — opened in text editor"

    send_notification("MJ 🕷️ — Code Ready!", f"{filename} is ready for you.")
    return f"Done! I wrote the code for {filename} {editor_msg}. It's saved at {full_path}"


# ══════════════════════════════════════════════════════════════════════════════
#  🔒  AUTO LOCK after idle
# ══════════════════════════════════════════════════════════════════════════════

_idle_timer = None

def _auto_lock(minutes, speak_fn):
    time.sleep(minutes * 60)
    speak_fn(f"Locking your screen now. You set a {minutes} minute timer.")
    os.system("loginctl lock-session")

def set_auto_lock(minutes, speak_fn):
    global _idle_timer
    if _idle_timer and _idle_timer.is_alive():
        return f"A lock timer is already running."
    _idle_timer = threading.Thread(
        target=_auto_lock, args=(minutes, speak_fn), daemon=True
    )
    _idle_timer.start()
    return f"Got it. I'll lock your screen in {minutes} minutes."

def cancel_auto_lock():
    global _idle_timer
    _idle_timer = None
    return "Auto-lock cancelled."


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER — called from system_tasks.execute_command
# ══════════════════════════════════════════════════════════════════════════════

def handle_mj_powers(command, speak_fn=None, ask_ai_fn=None):
    """
    Route MJ power commands. Returns response string or None.
    speak_fn  — needed for monitor alerts and auto-lock voice warnings
    ask_ai_fn — needed for AI code generation
    """
    c = command.lower().strip()

    # ── Terminal ──────────────────────────────────────────────────────────────
    if any(p in c for p in [
        "run command", "run terminal", "execute command",
        "terminal run", "run in terminal", "run shell"
    ]):
        return run_terminal_command(c)

    # ── File listing ──────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "list files", "show files", "what files",
        "what's in", "what is in", "files in",
        "what's on desktop", "show desktop"
    ]):
        loc = "desktop"
        for l in LOCATION_MAP:
            if l in c:
                loc = l
                break
        return list_directory(loc)

    # ── Move file ─────────────────────────────────────────────────────────────
    elif "move" in c and ("to" in c or "into" in c):
        # "move report.pdf from documents to desktop"
        match = re.search(
            r'move\s+([\w\.\-]+)\s+(?:from\s+)?(\w+)\s+to\s+(\w+)', c
        )
        if match:
            return move_file(match.group(1), match.group(2), match.group(3))
        return "Please say: move filename from location to location."

    # ── Delete file ───────────────────────────────────────────────────────────
    elif any(p in c for p in ["delete file", "remove file", "delete folder", "remove folder"]):
        match = re.search(r'(?:delete|remove)\s+(?:file|folder)?\s*([\w\.\-]+)(?:\s+from\s+(\w+))?', c)
        if match:
            fname = match.group(1)
            loc   = match.group(2) or "desktop"
            return delete_file(fname, loc)
        return "Please say: delete file filename from location."

    # ── Rename file ───────────────────────────────────────────────────────────
    elif "rename" in c and "to" in c:
        match = re.search(r'rename\s+([\w\.\-]+)\s+to\s+([\w\.\-]+)', c)
        if match:
            return rename_file(match.group(1), match.group(2))
        return "Please say: rename oldname to newname."

    # ── Read file ─────────────────────────────────────────────────────────────
    elif any(p in c for p in ["read file", "open file and read", "what's in file"]):
        match = re.search(r'(?:read|open)\s+(?:file\s+)?([\w\.\-]+)', c)
        if match:
            return read_file_content(match.group(1))
        return "Please say: read file filename."

    # ── Clipboard read ────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "read clipboard", "what's in clipboard", "what is in clipboard",
        "clipboard content", "paste content", "what did i copy"
    ]):
        return read_clipboard()

    # ── Clipboard write ───────────────────────────────────────────────────────
    elif any(p in c for p in ["copy to clipboard", "save to clipboard", "clipboard save"]):
        match = re.search(r'(?:copy|save)\s+(.+)\s+to\s+clipboard', c)
        if match:
            return write_clipboard(match.group(1))
        return "What should I copy to clipboard?"

    # ── Camera ────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "take photo", "take a photo", "take picture",
        "take a picture", "capture photo", "click photo",
        "open camera", "selfie"
    ]):
        return take_photo()

    # ── Browser new tab ───────────────────────────────────────────────────────
    elif any(p in c for p in ["new tab", "open tab", "open new tab"]):
        match = re.search(r'(?:open|new)\s+(?:a\s+)?(?:new\s+)?tab\s+(?:with\s+|for\s+|to\s+)?(.*)', c)
        url = match.group(1).strip() if match else ""
        if url and not url.startswith("http"):
            url = "https://www.google.com/search?q=" + url.replace(" ", "+")
        elif not url:
            url = "https://www.google.com"
        return open_new_tab(url)

    elif "close tab" in c:
        return close_browser_tab()

    # ── Brightness ────────────────────────────────────────────────────────────
    elif any(p in c for p in ["set brightness", "brightness to", "brightness at"]):
        match = re.search(r'(\d+)', c)
        if match:
            return set_brightness(int(match.group(1)))
        return "Please say a number like 'set brightness to 70'."

    elif "brightness up" in c or "increase brightness" in c:
        return set_brightness(80)

    elif "brightness down" in c or "decrease brightness" in c or "reduce brightness" in c:
        return set_brightness(40)

    # ── Night mode ────────────────────────────────────────────────────────────
    elif any(p in c for p in ["night mode", "night light", "warm screen", "red shift", "eye protection"]):
        return enable_night_mode()

    elif any(p in c for p in ["disable night", "turn off night", "normal screen", "day mode"]):
        return disable_night_mode()

    # ── Notifications ─────────────────────────────────────────────────────────
    elif any(p in c for p in ["send notification", "notify me", "show notification"]):
        # NOTE: "remind me" is handled by mj_agent.py reminder system — not here
        match = re.search(r'(?:notify|remind|notification)\s+(?:me\s+)?(?:that\s+|about\s+)?(.*)', c)
        msg = match.group(1).strip() if match else command
        return mj_notify(msg)

    # ── System monitor ────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "start monitor", "monitor system", "watch system",
        "start system monitor", "keep watch", "alert me if"
    ]):
        if speak_fn:
            return start_system_monitor(speak_fn)
        return "Monitor needs speak function — contact dev."

    elif any(p in c for p in ["stop monitor", "stop system monitor", "disable monitor"]):
        return stop_system_monitor()

    # ── Auto lock ─────────────────────────────────────────────────────────────
    elif any(p in c for p in ["lock in", "auto lock", "lock after", "lock screen in"]):
        match = re.search(r'(\d+)\s*(?:minute|min)', c)
        minutes = int(match.group(1)) if match else 5
        if speak_fn:
            return set_auto_lock(minutes, speak_fn)

    elif "cancel lock" in c or "cancel auto lock" in c:
        return cancel_auto_lock()

    # ── Write / generate code + open in editor ────────────────────────────────
    elif any(p in c for p in [
        "write code", "generate code", "create code",
        "write a", "create a", "make a", "build a",
        "write me", "code for"
    ]) and any(p in c for p in [
        "html", "css", "javascript", "js", "python", "py",
        "registration", "login", "form", "page", "app",
        "website", "script", "program", "function", "class",
        "api", "server", "database", "react", "vue"
    ]):
        if ask_ai_fn:
            return generate_and_open_code(command, ask_ai_fn)
        return "AI function not available for code generation."

    # ── Write file + open in VS Code (explicit save) ──────────────────────────
    elif any(p in c for p in ["open vscode and write", "open vs code and write",
                               "write file", "create and open"]):
        if ask_ai_fn:
            return generate_and_open_code(command, ask_ai_fn)

    return None  # Not an MJ powers command