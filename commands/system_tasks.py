# commands/system_tasks.py
# Veda AI Assistant — System Command Handler
# Paths auto-detected from current Linux user (works for ANY username)

import os
import re
import time
import subprocess
import webbrowser
from brain.ai_brain import ask_ai
from commands.system_info import handle_system_info_command
from commands.mj_powers import handle_mj_powers



# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def open_app(app_name, fallbacks=None):
    """Try to open an app with fallbacks. Non-blocking."""
    apps = [app_name] + (fallbacks or [])
    for app in apps:
        try:
            subprocess.Popen(
                app.split(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return True
        except FileNotFoundError:
            continue
    return False


def close_app(app_name):
    """Close a specific app by name."""
    result = subprocess.run(
        ["pkill", "-f", app_name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    return result.returncode == 0


def play_on_youtube(song):
    """Use yt-dlp + mpv to actually PLAY the song with audio."""
    try:
        print(f"🎵 Searching and playing: {song}")
        subprocess.Popen(
            ["mpv", f"ytdl://ytsearch1:{song}", "--no-video"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
    except FileNotFoundError:
        query = song.replace(" ", "+")
        webbrowser.open(f"https://www.youtube.com/results?search_query={query}")


def stop_music():
    """Stop any currently playing music."""
    subprocess.run(["pkill", "-9", "mpv"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-9", "aplay"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _launch_whatsapp():
    """Launch WhatsApp desktop app. Returns True if launched."""
    for cmd in ["whatsapp-linux-desktop", "whatsapp", "WhatsApp"]:
        try:
            subprocess.Popen([cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"[WhatsApp]: Launched via {cmd}")
            return True
        except FileNotFoundError:
            continue
    # Snap fallback
    r = subprocess.run(["snap", "run", "whatsapp-linux-desktop"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.returncode == 0


def send_whatsapp_message(contact_name, message):
    """
    Send WhatsApp message using the desktop WhatsApp Linux app.
    App: whatsapp-linux-desktop
    Flow: Launch → wait → dismiss popup → Ctrl+F search → Enter → type → send
    """
    try:
        import pyautogui
        import pyperclip

        # Validate inputs
        if not contact_name or not contact_name.strip():
            return "Please tell me who to send the message to."
        if not message or not message.strip():
            return "Please tell me what message to send."

        contact_name = contact_name.strip().title()  # "rajesh" → "Rajesh"
        message      = message.strip()

        print(f"📱 Sending to {contact_name}: {message}")

        # ── Step 1: Check if WhatsApp already running ─────────────────────────
        check = subprocess.run(
            ["pgrep", "-f", "whatsapp"],
            capture_output=True, text=True
        )
        already_open = check.returncode == 0

        if already_open:
            # Bring to foreground using wmctrl
            subprocess.run(
                ["wmctrl", "-a", "WhatsApp"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            time.sleep(1.5)
        else:
            _launch_whatsapp()
            print("[WhatsApp]: Waiting for app to load...")
            time.sleep(7)  # fresh launch needs more time

        # ── Step 2: Dismiss any popup ─────────────────────────────────────────
        pyautogui.press('escape')
        time.sleep(0.5)
        pyautogui.press('enter')
        time.sleep(0.6)
        pyautogui.press('escape')
        time.sleep(0.4)

        # ── Step 3: Search for contact using Ctrl+F ───────────────────────────
        # Ctrl+F = open search in WhatsApp desktop
        print(f"[WhatsApp]: Searching for {contact_name}...")
        pyautogui.hotkey('ctrl', 'f')
        time.sleep(1.5)

        # Clear search box and type contact name
        pyautogui.hotkey('ctrl', 'a')
        time.sleep(0.2)
        pyperclip.copy(contact_name)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(2.5)  # wait for search results to appear

        # ── Step 4: Open first result ─────────────────────────────────────────
        pyautogui.press('enter')
        time.sleep(1.8)

        # ── Step 5: Close search, focus message box ───────────────────────────
        pyautogui.press('escape')
        time.sleep(0.6)

        # Tab once → moves focus into message input area
        pyautogui.press('tab')
        time.sleep(0.5)

        # ── Step 6: Type message using clipboard (handles Hindi, emojis, spaces)
        print(f"[WhatsApp]: Typing message...")
        pyperclip.copy(message)
        pyautogui.hotkey('ctrl', 'v')
        time.sleep(0.4)

        # ── Step 7: Send ──────────────────────────────────────────────────────
        pyautogui.press('enter')
        time.sleep(0.5)

        print(f"[WhatsApp]: ✅ Message sent to {contact_name}!")
        return f"Done! Message sent to {contact_name}."

    except ImportError as e:
        pkg = "pyperclip" if "pyperclip" in str(e) else "pyautogui"
        return f"{pkg} not installed. Run: pip install {pkg} --break-system-packages"
    except Exception as e:
        return f"WhatsApp error: {e}"


# Words that are NOT valid contact names
WHATSAPP_INVALID_CONTACTS = [
    "message", "msg", "him", "her", "them", "it", "me",
    "again", "now", "please", "back", "another", "and", "the"
]

# Filler words before the actual message — strip these
# Covers speech recognition errors too (se=say, s=say, ko=to, etc.)
WHATSAPP_MSG_FILLERS = [
    "and say", "and tell", "and send", "and text",
    "and message", "and se", "and s", "and ko",
    "saying", "to say", "to tell", "to send",
    "that is", "that", "se", "ko bolo", "ko bol",
    "tell him", "tell her", "tell them",
    "with message", "with text",
]

def parse_whatsapp_command(command):
    """
    Parse WhatsApp commands — very tolerant of speech recognition errors.
    'se' = misheard 'say', 'sant' = misheard 'send', etc.
    Returns (contact_name, message) or (None, None).
    """
    cmd = command.strip()

    # ── Pattern: "whatsapp NAME <anything> MESSAGE" ───────────────────────
    # This single broad pattern handles ALL variations
    # Matches: "whatsapp Rajesh and say hello"
    #          "whatsapp Rajesh se good evening"   (se = misheard say)
    #          "whatsapp Rajesh good evening"       (no keyword at all)
    #          "whatsapp Prachi and tell her hi"
    m = re.search(r"whatsapp\s+(\w+)\s+(.+)", cmd, re.IGNORECASE)
    if m:
        contact = m.group(1).strip()
        raw_msg = m.group(2).strip()

        # Strip filler words from the start of the message
        msg = raw_msg
        for filler in WHATSAPP_MSG_FILLERS:
            pattern = r"^" + re.escape(filler) + r"\s*"
            msg = re.sub(pattern, "", msg, flags=re.IGNORECASE).strip()

        # If message is empty after stripping, use raw (user might have said filler AS message)
        if not msg:
            msg = raw_msg

        if contact.lower() not in WHATSAPP_INVALID_CONTACTS and len(msg) >= 1:
            return contact, msg

    # ── Pattern: "send message to NAME saying MESSAGE" ────────────────────
    m = re.search(
        r"send\s+(?:whatsapp\s+)?(?:a\s+)?message\s+to\s+(\w+)\s+(?:saying|that|:\s*)?(.+)",
        cmd, re.IGNORECASE
    )
    if m:
        contact = m.group(1).strip()
        message = m.group(2).strip()
        if contact.lower() not in WHATSAPP_INVALID_CONTACTS and message:
            return contact, message

    # ── Pattern: "text NAME MESSAGE" ──────────────────────────────────────
    m = re.search(r"(?:^|\s)text\s+(\w+)\s+(.+)", cmd, re.IGNORECASE)
    if m:
        contact = m.group(1).strip()
        message = m.group(2).strip()
        if contact.lower() not in WHATSAPP_INVALID_CONTACTS and message:
            return contact, message

    return None, None


def generate_code_file(prompt):
    """Ask AI to generate code and open in text editor."""
    ai_prompt = f"Write complete working code for: {prompt}. Return only the code, no explanations."
    code = ask_ai(ai_prompt, use_history=False)

    if any(w in prompt for w in ["html", "webpage", "website"]):
        file_name = "/tmp/generated_code.html"
    elif any(w in prompt for w in ["python", "script"]):
        file_name = "/tmp/generated_code.py"
    else:
        file_name = "/tmp/generated_code.txt"

    with open(file_name, "w") as f:
        f.write(code)

    open_app(f"gedit {file_name}", fallbacks=[
        f"mousepad {file_name}",
        f"xed {file_name}",
        f"gnome-terminal -- nano {file_name}"
    ])
    return "Code generated and opened in editor."


def close_all_apps():
    """Kill all common open GUI applications."""
    apps_to_kill = [
        "whatsapp", "firefox", "chrome", "chromium", "brave",
        "opera", "telegram", "discord", "slack", "spotify",
        "vlc", "rhythmbox", "totem", "eog", "nautilus",
        "gedit", "mousepad", "code", "gimp", "libreoffice", "mpv",
    ]
    killed = []
    for app in apps_to_kill:
        result = subprocess.run(["pkill", "-f", app],
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        if result.returncode == 0:
            killed.append(app)

    return f"Closed: {', '.join(killed)}" if killed else "No open applications found."


def power_off():
    os.system("shutdown -h now")
    return "Shutting down your laptop. Goodbye!"


def restart_laptop():
    os.system("shutdown -r now")
    return "Restarting your laptop. See you soon!"


# ══════════════════════════════════════════════════════════════════════════════
#  NEW: FOLDER CREATION
# ══════════════════════════════════════════════════════════════════════════════

# Auto-detect home dir — works for kali, root, ankit, ANY user
HOME         = os.path.expanduser("~")           # /home/kali  ← auto
CURRENT_USER = os.environ.get("USER", "user")    # "kali"

# Maps spoken location aliases → real paths (all built from HOME)
LOCATION_MAP = {
    "desktop":      os.path.join(HOME, "Desktop"),
    "documents":    os.path.join(HOME, "Documents"),
    "downloads":    os.path.join(HOME, "Downloads"),
    "pictures":     os.path.join(HOME, "Pictures"),
    "videos":       os.path.join(HOME, "Videos"),
    "music":        os.path.join(HOME, "Music"),
    "home":         HOME,
    "projects":     os.path.join(HOME, "Projects"),
    "workspace":    os.path.join(HOME, "workspace"),
    "dev":          os.path.join(HOME, "dev"),
    "ai_friend":    os.path.join(HOME, "Desktop", "ai_friend"),
    "temp":         "/tmp",
    "root":         "/",
}


def resolve_path(location_hint):
    """
    Convert a spoken location into a real filesystem path.
    Works for ANY Linux username — no hardcoded paths.
    Returns the resolved path string, or None if unrecognised.
    """
    loc = location_hint.strip().lower()

    # Direct alias match  (desktop, documents, downloads …)
    if loc in LOCATION_MAP:
        return LOCATION_MAP[loc]

    # Absolute path given verbatim (e.g. /home/kali/work or ~/work)
    expanded = os.path.expanduser(location_hint.strip())
    if os.path.isabs(expanded):
        return expanded

    # Relative path that actually exists under HOME
    candidate = os.path.join(HOME, location_hint.strip())
    if os.path.exists(candidate):
        return candidate

    # Partial alias match — e.g. user said "desktop folder" or "my documents"
    for key, path in LOCATION_MAP.items():
        if key in loc:
            return path

    return None


def create_folder(folder_name, location_hint="desktop"):
    """
    Create a new folder at the given location.

    Examples handled:
      "create folder abc on desktop"
      "make a new folder called projects in documents"
      "create folder test123"
    """
    base_path = resolve_path(location_hint)
    if not base_path:
        # Fall back to Desktop if we can't resolve
        base_path = LOCATION_MAP["desktop"]

    # Sanitise the folder name (no slashes, no weird chars)
    safe_name = re.sub(r'[^\w\s\-.]', '', folder_name).strip().replace(" ", "_")
    if not safe_name:
        return "I couldn't understand the folder name. Please try again."

    full_path = os.path.join(base_path, safe_name)

    if os.path.exists(full_path):
        return f"A folder named '{safe_name}' already exists at {base_path}."

    try:
        os.makedirs(full_path, exist_ok=True)
        print(f"📁 Folder created: {full_path}")
        # Use real path in reply so Veda speaks the actual location, not a placeholder
        return f"Done! Folder '{safe_name}' created at {full_path}"
    except PermissionError:
        return f"Permission denied. Cannot create folder at {full_path}"
    except Exception as e:
        return f"Failed to create folder: {e}"


def parse_create_folder_command(command):
    """
    Extract folder name and optional location from natural language.

    Handles:
      "create a new folder named abc on desktop"
      "make folder called projects in documents"
      "create folder test on desktop"
      "new folder abc"
      "create abc folder on desktop"
    Returns (folder_name, location_hint) or (None, None).
    """
    patterns = [
        # "create/make (a/new) folder (named/called) <name> (on/in/at) <location>"
        r"(?:create|make)\s+(?:a\s+)?(?:new\s+)?folder\s+(?:named|called|name)?\s*['\"]?(\w[\w\s\-\.]*?)['\"]?\s+(?:on|in|at|inside)\s+(\w+)",
        # "create/make folder <name>" — no location
        r"(?:create|make)\s+(?:a\s+)?(?:new\s+)?folder\s+(?:named|called|name)?\s*['\"]?(\w[\w\s\-\.]*?)['\"]?\s*$",
        # "new folder <name> on <location>"
        r"new\s+folder\s+(?:named|called)?\s*['\"]?(\w[\w\s\-\.]*?)['\"]?\s+(?:on|in|at|inside)\s+(\w+)",
        # "new folder <name>"
        r"new\s+folder\s+(?:named|called)?\s*['\"]?(\w[\w\s\-\.]*?)['\"]?\s*$",
        # "create <name> folder on <location>"
        r"(?:create|make)\s+['\"]?(\w[\w\s\-\.]*?)['\"]?\s+folder\s+(?:on|in|at|inside)\s+(\w+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, command, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            location = match.group(2).strip() if match.lastindex >= 2 else "desktop"
            return name, location

    return None, None


# ══════════════════════════════════════════════════════════════════════════════
#  NEW: FILE CREATION (with optional VS Code open)
# ══════════════════════════════════════════════════════════════════════════════

# Extension aliases the user might say
EXTENSION_MAP = {
    # Web
    "html":         ".html",
    "css":          ".css",
    "javascript":   ".js",
    "js":           ".js",
    "typescript":   ".ts",
    "ts":           ".ts",
    "jsx":          ".jsx",
    "tsx":          ".tsx",
    # Backend / scripting
    "python":       ".py",
    "py":           ".py",
    "java":         ".java",
    "cpp":          ".cpp",
    "c++":          ".cpp",
    "c":            ".c",
    "go":           ".go",
    "rust":         ".rs",
    "ruby":         ".rb",
    "php":          ".php",
    "swift":        ".swift",
    "kotlin":       ".kt",
    "shell":        ".sh",
    "bash":         ".sh",
    "sh":           ".sh",
    # Data / config
    "json":         ".json",
    "yaml":         ".yaml",
    "yml":          ".yml",
    "xml":          ".xml",
    "csv":          ".csv",
    "sql":          ".sql",
    "toml":         ".toml",
    # Docs
    "markdown":     ".md",
    "md":           ".md",
    "text":         ".txt",
    "txt":          ".txt",
    # React / Next
    "react":        ".jsx",
    "next":         ".jsx",
    "vue":          ".vue",
    "svelte":       ".svelte",
}


def resolve_filename(raw_name):
    """
    Ensure the filename has a proper extension.
    If the user said 'register.html' → keep it.
    If they said 'register html' or 'register in html' → 'register.html'.
    If no extension recognised → keep as-is (plain name).
    """
    raw_name = raw_name.strip()

    # Already has an extension like register.html
    if "." in raw_name:
        parts = raw_name.rsplit(".", 1)
        ext_hint = parts[1].lower()
        if ext_hint in EXTENSION_MAP:
            return parts[0] + EXTENSION_MAP[ext_hint]
        # Unknown extension — trust the user
        return raw_name

    # Try "register html" or "register in html" style
    tokens = raw_name.split()
    if len(tokens) >= 2:
        last = tokens[-1].lower()
        # Strip trailing filler words
        if last in ("file", "document", "doc"):
            tokens = tokens[:-1]
            last = tokens[-1].lower() if tokens else ""
        if last in EXTENSION_MAP:
            base = "_".join(tokens[:-1])
            return base + EXTENSION_MAP[last]

    # No extension info → return plain name
    return raw_name


def create_file_in_folder(file_name, folder_path, open_in_vscode=True):
    """
    Create a new (optionally empty) file at folder_path/file_name.
    If open_in_vscode is True, opens both the folder AND the file in VS Code.
    """
    safe_name = resolve_filename(file_name)
    full_path = os.path.join(folder_path, safe_name)

    if os.path.exists(full_path):
        if open_in_vscode:
            subprocess.Popen(
                ["code", folder_path, full_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return f"File '{safe_name}' already exists. Opened in VS Code."
        return f"File '{safe_name}' already exists at {folder_path}."

    try:
        os.makedirs(folder_path, exist_ok=True)
        with open(full_path, "w") as f:
            f.write("")            # create empty file
        print(f"📄 File created: {full_path}")

        if open_in_vscode:
            time.sleep(0.3)
            result = subprocess.run(
                ["which", "code"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            if result.returncode == 0:
                subprocess.Popen(
                    ["code", folder_path, full_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                return f"File '{safe_name}' created and opened in VS Code."
            else:
                # VS Code not found — fall back to gedit
                open_app(f"gedit {full_path}", fallbacks=[
                    f"mousepad {full_path}",
                    f"xed {full_path}",
                ])
                return f"File '{safe_name}' created. VS Code not found — opened in text editor."

        return f"File '{safe_name}' created at {folder_path}."

    except PermissionError:
        return f"Permission denied. Cannot create file at {folder_path}."
    except Exception as e:
        return f"Failed to create file: {e}"


def open_folder_in_file_manager(folder_path):
    """Open a folder in the system file manager (Nautilus/Thunar)."""
    if not os.path.exists(folder_path):
        return f"Folder not found: {folder_path}"
    for fm in ["nautilus", "thunar", "dolphin", "nemo", "pcmanfm"]:
        try:
            subprocess.Popen(
                [fm, folder_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            name = os.path.basename(folder_path)
            return f"Opened '{name}' folder in file manager."
        except FileNotFoundError:
            continue
    return "No file manager found."


def smart_open_folder(folder_name, location_hint=None, open_in="filemanager"):
    """
    Smart folder opener — finds ANY folder anywhere and opens it.
    open_in: 'filemanager' or 'vscode'
    """
    # Build search paths
    search_dirs = [
        LOCATION_MAP["desktop"],
        LOCATION_MAP["documents"],
        LOCATION_MAP["downloads"],
        HOME,
        LOCATION_MAP.get("projects", os.path.join(HOME, "Projects")),
    ]

    # If location hint given — resolve it first
    if location_hint:
        resolved = resolve_path(location_hint)
        if resolved:
            search_dirs.insert(0, resolved)

    # Direct exact match first
    for base in search_dirs:
        candidate = os.path.join(base, folder_name)
        if os.path.isdir(candidate):
            if open_in == "vscode":
                return open_folder_in_vscode(candidate)
            else:
                return open_folder_in_file_manager(candidate)

    # Case-insensitive search
    for base in search_dirs:
        if not os.path.exists(base):
            continue
        try:
            for item in os.listdir(base):
                if item.lower() == folder_name.lower() and                    os.path.isdir(os.path.join(base, item)):
                    full_path = os.path.join(base, item)
                    if open_in == "vscode":
                        return open_folder_in_vscode(full_path)
                    else:
                        return open_folder_in_file_manager(full_path)
        except PermissionError:
            continue

    # Partial match — folder name contains the query
    for base in search_dirs:
        if not os.path.exists(base):
            continue
        try:
            for item in os.listdir(base):
                if folder_name.lower() in item.lower() and                    os.path.isdir(os.path.join(base, item)):
                    full_path = os.path.join(base, item)
                    if open_in == "vscode":
                        return open_folder_in_vscode(full_path)
                    else:
                        return open_folder_in_file_manager(full_path)
        except PermissionError:
            continue

    return f"Folder '{folder_name}' not found. Check the name and try again."


def parse_smart_open_folder(command):
    """
    Parse open folder commands:
    'open abc folder'
    'open abc folder in vscode'
    'open abc folder on desktop'
    'open abc folder on desktop in vscode'
    'open documents folder'
    Returns (folder_name, location, open_in)
    """
    c = command.lower().strip()

    # Detect target app
    open_in = "vscode" if any(
        w in c for w in ["vscode", "vs code", "code", "in code"]
    ) else "filemanager"

    # Detect location
    location = None
    for loc in LOCATION_MAP.keys():
        if f"on {loc}" in c or f"in {loc}" in c or f"at {loc}" in c:
            location = loc
            break

    # Extract folder name — remove command keywords
    name = c
    for word in [
        "open", "folder", "directory", "vscode", "vs code",
        "in code", "file manager", "in vscode",
        "on desktop", "on documents", "on downloads",
        "on home", "on projects", "in desktop",
        "in documents", "in downloads",
        "show me", "show", "launch", "start"
    ]:
        name = name.replace(word, " ")

    # Also remove location words
    for loc in LOCATION_MAP.keys():
        name = name.replace(f"on {loc}", "").replace(f"in {loc}", "")

    # Remove leftover "in" at start or end
    name = re.sub(r'\s+in\s*$', '', name).strip()
    name = re.sub(r'^\s*in\s+', '', name).strip()
    name = " ".join(name.split()).strip()

    # If name matches a LOCATION_MAP key directly — open that location
    if name in LOCATION_MAP:
        return LOCATION_MAP[name], None, open_in

    return name if name else None, location, open_in


def open_folder_in_vscode(folder_path):
    """Open an existing folder/project in VS Code."""
    if not os.path.exists(folder_path):
        return f"Folder not found: {folder_path}"
    try:
        result = subprocess.run(
            ["which", "code"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        if result.returncode == 0:
            subprocess.Popen(
                ["code", folder_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return f"Opened '{os.path.basename(folder_path)}' in VS Code."
        else:
            return "VS Code is not installed or not in PATH."
    except Exception as e:
        return f"Error opening VS Code: {e}"


def parse_create_file_command(command):
    """
    Parse file-creation commands like:
      "create a file register.html in abc folder on desktop"
      "create file index.html on desktop"
      "create login.py in documents"
      "open vscode and create file app.js in projects on desktop"
      "make a new file called style.css in the abc folder on desktop"
    Returns (file_name, folder_path_or_hint) or (None, None).
    """
    patterns = [
        # "create (a) file <name> in <folder> (on|in) <location>"
        r"(?:create|make)\s+(?:a\s+)?(?:new\s+)?file\s+(?:named|called)?\s*['\"]?([\w\.\-]+(?:\s+\w+)?)['\"]?\s+(?:in|inside)\s+(?:the\s+)?(\w[\w\s]*?)\s+(?:folder\s+)?(?:on|in|at)\s+(\w+)",
        # "create (a) file <name> on|in <location>"  — no subfolder
        r"(?:create|make)\s+(?:a\s+)?(?:new\s+)?file\s+(?:named|called)?\s*['\"]?([\w\.\-]+(?:\s+\w+)?)['\"]?\s+(?:on|in|at|inside)\s+(?:the\s+)?(\w+)",
        # "create file <name>" — just a filename, default desktop
        r"(?:create|make)\s+(?:a\s+)?(?:new\s+)?file\s+(?:named|called)?\s*['\"]?([\w\.\-]+(?:\s+\w+)?)['\"]?\s*$",
        # "open vscode and create file <name> in <folder> on <location>"
        r"(?:open\s+vscode\s+and\s+)?create\s+file\s+['\"]?([\w\.\-]+(?:\s+\w+)?)['\"]?\s+(?:in|inside)\s+(?:the\s+)?(\w[\w\s]*?)\s+(?:folder\s+)?(?:on|in|at)\s+(\w+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, command, re.IGNORECASE)
        if match:
            groups = match.groups()
            file_name = groups[0].strip()

            if len(groups) == 3:
                # file_name, subfolder, location
                sub_folder = groups[1].strip()
                location   = groups[2].strip()
                base_path  = resolve_path(location) or LOCATION_MAP["desktop"]
                folder_path = os.path.join(base_path, sub_folder)
            elif len(groups) == 2:
                # file_name, location (could be a location alias OR subfolder name)
                hint = groups[1].strip()
                resolved = resolve_path(hint)
                if resolved:
                    folder_path = resolved
                else:
                    # treat as subfolder inside Desktop
                    folder_path = os.path.join(LOCATION_MAP["desktop"], hint)
            else:
                folder_path = LOCATION_MAP["desktop"]

            return file_name, folder_path

    return None, None


def parse_open_vscode_folder_command(command):
    """
    Parse commands like:
      "open desktop abc folder in vscode"
      "open vscode in projects folder"
      "open abc in vscode"
    Returns folder_path or None.
    """
    patterns = [
        # "open <location> <folder> in vscode"
        r"open\s+(\w+)\s+(\w[\w\s]*?)\s+(?:folder\s+)?(?:in|with)\s+(?:vs\s?code|vscode|code)",
        # "open vscode in <folder> folder"
        r"open\s+(?:vs\s?code|vscode|code)\s+(?:in|at|for|with)?\s+(?:the\s+)?(\w[\w\s]*?)\s+(?:folder|project|directory)?\s*(?:on|in|at)\s+(\w+)",
        # "open <name> in vscode"
        r"open\s+['\"]?(\w[\w\s\-\.]*?)['\"]?\s+(?:in|with)\s+(?:vs\s?code|vscode|code)",
    ]

    for pattern in patterns:
        match = re.search(pattern, command, re.IGNORECASE)
        if match:
            groups = match.groups()
            if len(groups) == 2:
                g1, g2 = groups[0].strip(), groups[1].strip()
                # Determine which is location and which is folder name
                if resolve_path(g1):
                    base = resolve_path(g1)
                    folder_path = os.path.join(base, g2)
                elif resolve_path(g2):
                    base = resolve_path(g2)
                    folder_path = os.path.join(base, g1)
                else:
                    # Neither is a known alias — assume Desktop/g1
                    folder_path = os.path.join(LOCATION_MAP["desktop"], g1)
            else:
                name = groups[0].strip()
                resolved = resolve_path(name)
                folder_path = resolved if resolved else os.path.join(
                    LOCATION_MAP["desktop"], name
                )
            return folder_path

    return None


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN COMMAND ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def execute_command(command, speak_fn=None, ask_ai_fn=None):
    command_raw = command.strip()
    command     = command_raw.lower()

    # ── WhatsApp Messaging ────────────────────────────────────────────────────
    if any(w in command for w in ["whatsapp", "text", "message"]) and \
       any(w in command for w in ["send", "say", "tell", "write", "hii", "hi", "hello"]):
        contact, message = parse_whatsapp_command(command)
        if contact and message:
            return send_whatsapp_message(contact, message)

    # ── Create Folder ─────────────────────────────────────────────────────────
    if any(p in command for p in [
        "create folder", "make folder", "new folder",
        "create a folder", "make a folder", "make a new folder",
        "create new folder", "create directory"
    ]):
        folder_name, location = parse_create_folder_command(command)
        if folder_name:
            return create_folder(folder_name, location or "desktop")
        return "Please tell me the folder name and where to create it. For example: 'create folder abc on desktop'"

    # ── Create File (with VS Code) ────────────────────────────────────────────
    if any(p in command for p in [
        "create file", "make file", "new file",
        "create a file", "make a new file", "create new file"
    ]):
        file_name, folder_path = parse_create_file_command(command)
        if file_name:
            open_in_code = "vscode" in command or "vs code" in command or "code" in command
            return create_file_in_folder(file_name, folder_path, open_in_vscode=open_in_code)
        return "Please tell me the file name. For example: 'create file register.html on desktop'"

    # ── Open Folder in VS Code ────────────────────────────────────────────────
    if ("vscode" in command or "vs code" in command or "open code" in command) and \
       any(w in command for w in ["folder", "project", "directory", "open"]):
        # "open abc folder in vscode" / "open vscode for projects"
        folder_path = parse_open_vscode_folder_command(command)
        if folder_path:
            return open_folder_in_vscode(folder_path)

    # ── Open Apps ─────────────────────────────────────────────────────────────
    if "open calculator" in command:
        success = open_app("gnome-calculator", fallbacks=["kcalc", "xcalc"])
        return "Opening calculator for you." if success else "Calculator app not found on your system."

    elif "open terminal" in command:
        success = open_app("gnome-terminal", fallbacks=["xterm", "konsole"])
        return "Terminal is open." if success else "No terminal app found."

    elif "open text editor" in command or "open editor" in command:
        success = open_app("gedit", fallbacks=["mousepad", "xed"])
        return "Text editor is open." if success else "No text editor found."

    elif "open vscode" in command or "open vs code" in command:
        success = open_app("code")
        return "VS Code is open." if success else "VS Code is not installed."

    elif "open files" in command or "file manager" in command:
        success = open_app("nautilus", fallbacks=["thunar", "dolphin"])
        return "File manager is open." if success else "No file manager found."

    elif "open browser" in command or "open firefox" in command or "open chrome" in command:
        success = open_app("firefox", fallbacks=["google-chrome", "chromium-browser"])
        return "Browser is open." if success else "No browser found on your system."

    elif "open brave" in command:
        success = open_app("brave-browser", fallbacks=["brave"])
        return "Brave browser is open." if success else "Brave is not installed."

    elif "open telegram" in command:
        success = open_app("telegram-desktop", fallbacks=["telegram"])
        return "Telegram is open." if success else "Telegram is not installed."

    elif "open spotify" in command:
        success = open_app("spotify")
        return "Spotify is open." if success else "Spotify is not installed."

    elif "open discord" in command:
        success = open_app("discord")
        return "Discord is open." if success else "Discord is not installed."

    elif "open vlc" in command:
        success = open_app("vlc")
        return "VLC is open." if success else "VLC is not installed."

    # ── Close Specific Apps ───────────────────────────────────────────────────
    elif "close calculator" in command:
        return "Done, calculator closed." if close_app("gnome-calculator") else "Calculator wasn't open."

    elif "close terminal" in command:
        return "Done, terminal closed." if close_app("gnome-terminal") else "Terminal wasn't open."

    elif "close browser" in command or "close firefox" in command:
        # Kill ALL firefox-related processes — pkill -f covers all of them
        r1 = subprocess.run(["pkill", "-f", "firefox"],   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r2 = subprocess.run(["pkill", "-f", "Firefox"],   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r3 = subprocess.run(["pkill", "-f", "firefox-esr"],stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        closed = any(r.returncode == 0 for r in [r1, r2, r3])
        return "Firefox closed." if closed else "Firefox was not open."

    elif "close chrome" in command:
        return "Chrome closed." if close_app("chrome") else "Chrome wasn't open."

    elif "close brave" in command:
        return "Brave closed." if close_app("brave") else "Brave wasn't open."

    elif "close vscode" in command or "close code" in command:
        return "VS Code closed." if close_app("code") else "VS Code wasn't open."

    elif "close telegram" in command:
        return "Telegram closed." if close_app("telegram") else "Telegram wasn't open."

    elif "close spotify" in command:
        return "Spotify closed." if close_app("spotify") else "Spotify wasn't open."

    elif "close discord" in command:
        return "Discord closed." if close_app("discord") else "Discord wasn't open."

    elif "close whatsapp" in command:
        return "WhatsApp closed." if close_app("whatsapp") else "WhatsApp wasn't open."

    elif "close vlc" in command:
        return "VLC closed." if close_app("vlc") else "VLC wasn't open."

    # ── Websites ──────────────────────────────────────────────────────────────
    elif "open youtube" in command or ("youtube" in command and "play" in command):
        # "open youtube and play shape of you" → search and autoplay on YouTube
        # "open youtube and search lo-fi" → search results
        # "open youtube" alone → just open homepage
        song_match = None
        for pattern in [
            r"(?:open youtube and )?play\s+(.+?)(?:\s+on youtube)?$",
            r"youtube\s+(?:and\s+)?(?:play|search)\s+(.+)",
            r"(?:search|find)\s+(.+?)\s+on youtube",
        ]:
            import re as _re
            m = _re.search(pattern, command, _re.IGNORECASE)
            if m:
                song_match = m.group(1).strip()
                break
        if song_match:
            # Open YouTube search — autoplay first result
            query = song_match.replace(" ", "+")
            url = f"https://www.youtube.com/results?search_query={query}&autoplay=1"
            webbrowser.open(url)
            return f"Opening YouTube and searching for {song_match}."
        else:
            webbrowser.open("https://www.youtube.com")
            return "Opening YouTube."

    elif "open google" in command:
        webbrowser.open("https://www.google.com")
        return "Opening Google"

    elif "open github" in command:
        webbrowser.open("https://www.github.com")
        return "Opening GitHub"

    elif "open instagram" in command:
        webbrowser.open("https://www.instagram.com")
        return "Opening Instagram"

    elif "open whatsapp" in command:
        # Use desktop app — more reliable than browser
        launched = False
        for cmd in ["whatsapp-linux-desktop", "whatsapp", "WhatsApp"]:
            try:
                subprocess.Popen([cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                launched = True
                break
            except FileNotFoundError:
                continue
        if not launched:
            subprocess.Popen(["snap", "run", "whatsapp-linux-desktop"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "Opening WhatsApp desktop app."

    elif "open twitter" in command or "open x" in command:
        webbrowser.open("https://www.twitter.com")
        return "Opening Twitter"

    elif "open linkedin" in command:
        webbrowser.open("https://www.linkedin.com")
        return "Opening LinkedIn"

    elif "open stackoverflow" in command or "open stack overflow" in command:
        webbrowser.open("https://www.stackoverflow.com")
        return "Opening Stack Overflow"

    elif "open chatgpt" in command:
        webbrowser.open("https://chat.openai.com")
        return "Opening ChatGPT"

    elif "open reddit" in command:
        webbrowser.open("https://www.reddit.com")
        return "Opening Reddit"

    # ── Music ─────────────────────────────────────────────────────────────────
    elif "play" in command:
        import re as _re
        # "play X on youtube" → open YouTube search with autoplay
        yt_match = _re.search(r"play\s+(.+?)\s+on\s+youtube", command)
        if yt_match:
            song = yt_match.group(1).strip()
            query = song.replace(" ", "+")
            webbrowser.open(f"https://www.youtube.com/results?search_query={query}&autoplay=1")
            return f"Opening YouTube and playing {song}."

        # "play X" → mpv audio (no browser)
        song = command.replace("play", "").strip()
        # Remove filler words
        for filler in ["me", "the", "song", "music", "please"]:
            song = song.replace(f" {filler} ", " ").strip()
        if not song:
            return "Please tell me the song name."
        play_on_youtube(song)
        return f"Playing {song}."

    elif any(phrase in command for phrase in [
        "stop music", "stop song", "stop playing",
        "pause music", "stop the music", "stop the song",
        "mute music", "kill music", "music off",
        "music stop", "gaana band", "gaana rok",
        "no music", "shut up music"
    ]):
        stop_music()
        return "Music stopped."

    # ── Search ────────────────────────────────────────────────────────────────
    elif "search" in command:
        query = command.replace("search", "").strip()
        if not query:
            return "What should I search for?"
        webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        return f"Searching Google for {query}"

    # ── System Controls ───────────────────────────────────────────────────────
    elif "screenshot" in command:
        subprocess.Popen(["gnome-screenshot", "-i"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "Opening screenshot tool"

    elif "lock screen" in command:
        os.system("loginctl lock-session")
        return "Locking screen"

    elif "volume up" in command:
        os.system("amixer -D pulse sset Master 10%+")
        return "Volume increased"

    elif "volume down" in command:
        os.system("amixer -D pulse sset Master 10%-")
        return "Volume decreased"

    elif "mute" in command or "unmute" in command:
        os.system("amixer -D pulse sset Master toggle")
        return "Toggling mute"

    # ── Close All ─────────────────────────────────────────────────────────────
    elif any(phrase in command for phrase in [
        "close all", "close everything", "close all tabs",
        "close all applications", "kill all apps"
    ]):
        return close_all_apps()

    # ── Power Off ─────────────────────────────────────────────────────────────
    elif any(phrase in command for phrase in [
        "power off", "shut down", "shutdown",
        "turn off laptop", "switch off"
    ]):
        from voice.speak import speak
        speak("Shutting down in 3 seconds. Goodbye!")
        time.sleep(3)
        power_off()
        return "Shutting down..."

    # ── Restart ───────────────────────────────────────────────────────────────
    elif any(phrase in command for phrase in [
        "restart", "reboot", "restart laptop", "reboot laptop"
    ]):
        from voice.speak import speak
        speak("Restarting in 3 seconds!")
        time.sleep(3)
        restart_laptop()
        return "Restarting..."

    # ── Code Generation ───────────────────────────────────────────────────────
    elif ("write" in command or "generate" in command) and "code" in command:
        return generate_code_file(command)

    # ── System Info & Laptop Awareness ────────────────────────────────────────
    sys_info_result = handle_system_info_command(command)
    if sys_info_result:
        return sys_info_result

    # ── MJ Full Laptop Powers ─────────────────────────────────────────────────
    mj_result = handle_mj_powers(command, speak_fn=speak_fn, ask_ai_fn=ask_ai_fn)
    if mj_result:
        return mj_result

    return None  # Not a system command → let AI handle it