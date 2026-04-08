# brain/mj_self_heal.py
# MJ — Self Healing & Recovery Module
# For developers/coders like Ankit (MCA 1st year)
# 1. Auto-fix code in ANY IDE (VS Code, terminal, Jupyter)
# 2. Self-healing commands — 3 fallback attempts
# 3. Offline mode switching
# 4. Mic failure → keyboard input
# 5. MJ fixes her own bugs automatically

import os
import re
import sys
import json
import time
import subprocess
import threading
import traceback
from datetime import datetime
from pathlib import Path

HOME        = os.path.expanduser("~")
HEAL_LOG    = os.path.join(HOME, ".mj_heal_log.json")
ERROR_DB    = os.path.join(HOME, ".mj_error_db.json")
OFFLINE_FLAG= os.path.join(HOME, ".mj_offline_mode")


# ══════════════════════════════════════════════════════════════════════════════
#  💻 1. AUTO CODE FIXER — detects and fixes code in real time
#  Works with VS Code, terminal, any IDE
# ══════════════════════════════════════════════════════════════════════════════

# Error patterns and their fixes
ERROR_PATTERNS = {
    # Python errors
    "SyntaxError": {
        "detect":  r"SyntaxError: (.+)",
        "fix_type": "syntax",
        "description": "Python syntax error"
    },
    "IndentationError": {
        "detect":  r"IndentationError: (.+)",
        "fix_type": "indent",
        "description": "Indentation problem"
    },
    "NameError": {
        "detect":  r"NameError: name '(.+)' is not defined",
        "fix_type": "undefined_var",
        "description": "Variable not defined"
    },
    "ImportError": {
        "detect":  r"(?:Import|Module)Error: (.+)",
        "fix_type": "import",
        "description": "Missing import or module"
    },
    "TypeError": {
        "detect":  r"TypeError: (.+)",
        "fix_type": "type",
        "description": "Type mismatch"
    },
    "AttributeError": {
        "detect":  r"AttributeError: (.+)",
        "fix_type": "attribute",
        "description": "Wrong attribute"
    },
    "FileNotFoundError": {
        "detect":  r"FileNotFoundError: (.+)",
        "fix_type": "file",
        "description": "File not found"
    },
    "KeyError": {
        "detect":  r"KeyError: (.+)",
        "fix_type": "key",
        "description": "Dictionary key missing"
    },
    "IndexError": {
        "detect":  r"IndexError: (.+)",
        "fix_type": "index",
        "description": "List index out of range"
    },
    "ZeroDivisionError": {
        "detect":  r"ZeroDivisionError",
        "fix_type": "division",
        "description": "Division by zero"
    },
    # JavaScript errors
    "ReferenceError": {
        "detect":  r"ReferenceError: (.+)",
        "fix_type": "js_ref",
        "description": "JS variable not defined"
    },
    "SyntaxError_JS": {
        "detect":  r"SyntaxError: Unexpected token (.+)",
        "fix_type": "js_syntax",
        "description": "JS syntax error"
    },
    # C/C++ errors
    "segfault": {
        "detect":  r"Segmentation fault",
        "fix_type": "memory",
        "description": "Memory access error"
    },
    "undefined_reference": {
        "detect":  r"undefined reference to '(.+)'",
        "fix_type": "linker",
        "description": "Linker error"
    },
}


def detect_error_in_text(text):
    """
    Detect what kind of error is in the given text.
    Returns (error_type, error_message, line_number) or None
    """
    for err_name, info in ERROR_PATTERNS.items():
        m = re.search(info["detect"], text, re.IGNORECASE)
        if m:
            msg = m.group(1) if m.lastindex else err_name
            # Try to get line number
            line_match = re.search(r'line (\d+)', text)
            line_num   = int(line_match.group(1)) if line_match else None
            return err_name, msg, line_num, info["description"]
    return None


def auto_fix_code(file_path, error_text, ask_ai_fn, speak_fn=None):
    """
    THE MAGIC FUNCTION — reads code file + error → fixes it automatically.
    Works like magic for Ankit! 🪄
    """
    if not os.path.exists(file_path):
        return None, "File not found"

    # Read the code
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            original_code = f.read()
    except Exception as e:
        return None, f"Could not read file: {e}"

    if speak_fn:
        speak_fn(f"Found an error in {os.path.basename(file_path)}. Let me fix it!")

    # Detect error type
    error_info = detect_error_in_text(error_text)

    # Build smart fix prompt
    lang = detect_language_from_extension(file_path)

    prompt = f"""You are an expert {lang} developer. Fix this code error.

ERROR:
{error_text[:500]}

ORIGINAL CODE:
{original_code[:3000]}

Rules:
1. Return ONLY the complete fixed code — no explanation, no markdown
2. Fix the exact error — don't change anything else
3. Keep the same structure and style
4. Make minimum changes needed"""

    if speak_fn:
        speak_fn("Analyzing the error and writing the fix...")

    # Get AI fix
    fixed_code = ask_ai_fn(prompt, use_history=False)

    # Clean AI response — remove markdown if any
    fixed_code = re.sub(r'```\w*\n?', '', fixed_code)
    fixed_code = re.sub(r'```', '', fixed_code)
    fixed_code = fixed_code.strip()

    if not fixed_code or len(fixed_code) < 10:
        return None, "AI couldn't generate a fix"

    # Backup original
    backup_path = file_path + ".bak"
    with open(backup_path, 'w') as f:
        f.write(original_code)

    # Write fixed code
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(fixed_code)

    # Log the fix
    log_heal_action("CODE_FIX", file_path, error_text[:100])

    if speak_fn:
        speak_fn(f"Done! Fixed the error in {os.path.basename(file_path)}. Original backed up.")

    return fixed_code, None


def detect_language_from_extension(file_path):
    """Detect programming language from file extension."""
    ext_map = {
        ".py":   "Python",
        ".js":   "JavaScript",
        ".ts":   "TypeScript",
        ".java": "Java",
        ".cpp":  "C++",
        ".c":    "C",
        ".html": "HTML",
        ".css":  "CSS",
        ".php":  "PHP",
        ".sql":  "SQL",
        ".sh":   "Bash",
        ".r":    "R",
    }
    ext = os.path.splitext(file_path)[1].lower()
    return ext_map.get(ext, "programming")


def watch_terminal_for_errors(ask_ai_fn, speak_fn):
    """
    Monitor terminal output for errors in real time.
    When error detected → auto fix the last run file.
    """
    # Get last modified Python file on Desktop
    desktop = os.path.join(HOME, "Desktop")

    def _find_last_py_file():
        py_files = list(Path(desktop).rglob("*.py"))
        if not py_files:
            py_files = list(Path(HOME).glob("*.py"))
        if py_files:
            return str(max(py_files, key=lambda f: f.stat().st_mtime))
        return None

    def _run_and_fix(file_path):
        """Run a Python file and auto-fix if it errors."""
        result = subprocess.run(
            ["python3", file_path],
            capture_output=True, text=True, timeout=30,
            cwd=os.path.dirname(file_path)
        )

        if result.returncode != 0:
            error = result.stderr
            if error:
                error_info = detect_error_in_text(error)
                if error_info:
                    err_type, err_msg, line, desc = error_info
                    speak_fn(f"Ankit! Your code has a {desc} on line {line or 'unknown'}. Fixing it now!")
                    fixed, err = auto_fix_code(file_path, error, ask_ai_fn, speak_fn)
                    if fixed:
                        # Try running again
                        result2 = subprocess.run(
                            ["python3", file_path],
                            capture_output=True, text=True, timeout=30
                        )
                        if result2.returncode == 0:
                            speak_fn("Fixed and runs perfectly now! Magic na? 🪄")
                            return True
                        else:
                            speak_fn("Fixed the first error. There might be more. Check the file.")
                            return False
        return result.returncode == 0

    return _run_and_fix


def run_file_with_autofix(file_path, ask_ai_fn, speak_fn, max_attempts=3):
    """
    Run a file and auto-fix errors up to max_attempts times.
    This is the MAGIC — keeps fixing until it runs! 🪄
    """
    attempt = 0
    current_file = file_path

    while attempt < max_attempts:
        attempt += 1
        speak_fn(f"Running {os.path.basename(current_file)}..." if attempt == 1
                 else f"Attempt {attempt} — trying fix...")

        result = subprocess.run(
            ["python3", current_file],
            capture_output=True, text=True, timeout=30,
            cwd=os.path.dirname(current_file)
        )

        if result.returncode == 0:
            output = result.stdout.strip()
            if output:
                speak_fn(f"Ran successfully! Output: {output[:100]}")
            else:
                speak_fn("Ran successfully! No errors.")
            return True, result.stdout

        # Error detected — auto fix
        error = result.stderr
        if not error:
            speak_fn("Failed but no error message. Check the code.")
            return False, None

        error_info = detect_error_in_text(error)
        if not error_info:
            speak_fn(f"Error: {error[:100]}")
            return False, None

        err_type, err_msg, line, desc = error_info

        if attempt < max_attempts:
            speak_fn(f"{desc} found! Auto-fixing attempt {attempt}...")
            fixed, fix_err = auto_fix_code(current_file, error, ask_ai_fn)
            if fix_err:
                speak_fn(f"Could not auto-fix: {fix_err}")
                return False, None
        else:
            speak_fn(f"Tried {max_attempts} times. Error persists: {desc}. Opening file for you.")
            subprocess.Popen(["code", current_file])
            return False, None

    return False, None


# ══════════════════════════════════════════════════════════════════════════════
#  🔄 2. SELF-HEALING COMMANDS — 3 fallback attempts
# ══════════════════════════════════════════════════════════════════════════════

# Maps each command type to fallback alternatives
COMMAND_FALLBACKS = {
    "screenshot": [
        ["scrot", "{output}"],
        ["import", "-window", "root", "{output}"],
        ["gnome-screenshot", "-f", "{output}"],
        ["xwd", "-root", "-out", "{output}.xwd"],
    ],
    "play_audio": [
        ["mpv", "--no-terminal", "{file}"],
        ["ffplay", "-nodisp", "-autoexit", "{file}"],
        ["aplay", "{file}"],
        ["cvlc", "--play-and-exit", "{file}"],
    ],
    "open_browser": [
        ["firefox", "{url}"],
        ["google-chrome", "{url}"],
        ["chromium-browser", "{url}"],
        ["brave-browser", "{url}"],
        ["xdg-open", "{url}"],
    ],
    "open_editor": [
        ["code", "{file}"],
        ["gedit", "{file}"],
        ["nano", "{file}"],
        ["vim", "{file}"],
    ],
    "text_to_speech": [
        ["gtts"],      # handled separately
        ["espeak", "-v", "en+f4", "{text}"],
        ["festival", "--tts"],
    ],
    "speech_to_text": [
        ["google_stt"],   # handled separately
        ["sphinx_stt"],   # offline
        ["keyboard_input"], # last resort
    ],
}


def try_with_fallbacks(command_type, **kwargs):
    """
    Try a command with automatic fallbacks.
    Returns (success, output, method_used)
    """
    fallbacks = COMMAND_FALLBACKS.get(command_type, [])

    for i, cmd_template in enumerate(fallbacks):
        try:
            # Fill in template variables
            cmd = []
            for part in cmd_template:
                for key, val in kwargs.items():
                    part = part.replace(f"{{{key}}}", str(val))
                cmd.append(part)

            if cmd[0] in ["gtts", "google_stt", "sphinx_stt", "keyboard_input"]:
                # Special handlers
                if cmd[0] == "gtts" and "text" in kwargs:
                    from voice.speak import speak_gtts
                    result = speak_gtts(kwargs["text"])
                    if result:
                        return True, None, "gtts"
                continue

            result = subprocess.run(
                cmd, capture_output=True, timeout=15
            )

            if result.returncode == 0:
                log_heal_action(
                    "FALLBACK_SUCCESS",
                    command_type,
                    f"Method {i+1}: {cmd[0]}"
                )
                return True, result.stdout, cmd[0]

        except FileNotFoundError:
            continue  # Tool not installed, try next
        except Exception as e:
            continue

    log_heal_action("FALLBACK_EXHAUSTED", command_type, "All methods failed")
    return False, None, None


def take_screenshot_healed(output_path=None):
    """Take screenshot with automatic fallbacks."""
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = os.path.join(HOME, "Pictures", f"screenshot_{ts}.png")

    success, _, method = try_with_fallbacks(
        "screenshot", output=output_path
    )
    if success:
        return output_path, method
    return None, None


# ══════════════════════════════════════════════════════════════════════════════
#  📡 3. OFFLINE MODE — auto-detects and switches gracefully
# ══════════════════════════════════════════════════════════════════════════════

_is_offline       = False
_offline_monitor  = False


def check_internet():
    """Quick internet check."""
    try:
        import urllib.request
        urllib.request.urlopen("https://www.google.com", timeout=3)
        return True
    except Exception:
        return False


def is_offline_mode():
    return _is_offline


def switch_to_offline(speak_fn=None):
    """Switch MJ to offline mode gracefully."""
    global _is_offline
    _is_offline = True

    # Create flag file
    with open(OFFLINE_FLAG, 'w') as f:
        f.write(datetime.now().isoformat())

    if speak_fn:
        speak_fn("Internet is down. Switching to offline mode. Some features will be limited.")

    log_heal_action("MODE_SWITCH", "offline", "Internet unavailable")


def switch_to_online(speak_fn=None):
    """Switch back to online mode."""
    global _is_offline
    _is_offline = False

    if os.path.exists(OFFLINE_FLAG):
        os.remove(OFFLINE_FLAG)

    if speak_fn:
        speak_fn("Internet is back! Switching to full mode.")

    log_heal_action("MODE_SWITCH", "online", "Internet restored")


def start_connectivity_monitor(speak_fn):
    """Background thread monitoring internet connection."""
    global _offline_monitor

    if _offline_monitor:
        return

    _offline_monitor = True

    def _loop():
        was_online = check_internet()

        while _offline_monitor:
            is_online = check_internet()

            if was_online and not is_online:
                switch_to_offline(speak_fn)
            elif not was_online and is_online:
                switch_to_online(speak_fn)

            was_online = is_online
            time.sleep(30)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print("📡 Connectivity monitor started")


def get_offline_alternative(feature):
    """Return offline alternative for a feature."""
    alternatives = {
        "weather":   "I can't check weather offline. Last known: check weather app on phone.",
        "news":      "No news available offline. Connect to internet for updates.",
        "stt":       "Using offline speech recognition — less accurate.",
        "tts":       "Using espeak offline voice.",
        "whatsapp":  "WhatsApp needs internet. Message will be queued.",
        "stock":     "Can't fetch stock prices offline.",
        "gtts":      "Using espeak instead — sounds different but works.",
    }
    return alternatives.get(feature, f"{feature} requires internet connection.")


# ══════════════════════════════════════════════════════════════════════════════
#  🎤 4. MIC FAILURE → KEYBOARD INPUT
# ══════════════════════════════════════════════════════════════════════════════

_keyboard_mode    = False
_keyboard_thread  = None
_keyboard_queue   = []


def switch_to_keyboard_mode(speak_fn=None):
    """Switch to keyboard input when mic fails."""
    global _keyboard_mode
    _keyboard_mode = True

    if speak_fn:
        speak_fn("Microphone not working. Switching to keyboard mode. Type your commands.")

    print("\n" + "="*50)
    print("⌨️  KEYBOARD MODE ACTIVE — Type your commands")
    print("="*50)

    log_heal_action("INPUT_SWITCH", "keyboard", "Mic failed")


def get_keyboard_input():
    """Get input from keyboard when in keyboard mode."""
    try:
        command = input("⌨️  You: ").strip()
        return command.lower() if command else ""
    except (EOFError, KeyboardInterrupt):
        return ""


def smart_listen(timeout=10, phrase_limit=20):
    """
    Smart listen — tries mic, falls back to keyboard.
    This replaces the regular listen() function.
    """
    global _keyboard_mode

    if _keyboard_mode:
        return get_keyboard_input()

    # Try normal mic listening
    try:
        from voice.listen import listen
        result = listen(timeout=timeout, phrase_limit=phrase_limit)
        if result is not None:
            return result

    except Exception as e:
        error_str = str(e)
        # Mic errors
        if any(code in error_str for code in ["9985", "9997", "No Default Input"]):
            print(f"[Mic Error]: {e}")
            switch_to_keyboard_mode()
            return get_keyboard_input()

    return ""


def try_restore_mic():
    """Try to restore mic after failure."""
    global _keyboard_mode

    try:
        import speech_recognition as sr
        r  = sr.Recognizer()
        with sr.Microphone(device_index=9) as source:
            r.adjust_for_ambient_noise(source, duration=0.5)
        _keyboard_mode = False
        log_heal_action("MIC_RESTORED", "microphone", "Mic working again")
        return True
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════════════════════
#  🐛 5. MJ FIXES HER OWN BUGS
#  Reviews error logs and rewrites her own code
# ══════════════════════════════════════════════════════════════════════════════

MJ_PROJECT_DIR = os.path.join(HOME, "Desktop", "ai_friend")


def load_error_db():
    if os.path.exists(ERROR_DB):
        try:
            with open(ERROR_DB) as f:
                return json.load(f)
        except:
            pass
    return {"errors": [], "fixed": []}


def save_error_db(data):
    with open(ERROR_DB, 'w') as f:
        json.dump(data, f, indent=2)


def log_runtime_error(error, module, command):
    """Log every runtime error MJ encounters."""
    db = load_error_db()
    db["errors"].append({
        "time":    datetime.now().isoformat(),
        "error":   str(error)[:200],
        "module":  module,
        "command": command[:100],
        "fixed":   False,
    })
    db["errors"] = db["errors"][-100:]
    save_error_db(db)


def self_diagnose(ask_ai_fn, speak_fn=None):
    """
    MJ analyzes her own error logs and fixes her code.
    Run this at midnight or on demand.
    """
    db     = load_error_db()
    errors = [e for e in db["errors"] if not e["fixed"]]

    if not errors:
        return "No errors to fix! MJ is running perfectly."

    if speak_fn:
        speak_fn(f"Found {len(errors)} errors in my logs. Analyzing them now...")

    # Group errors by module
    by_module = {}
    for err in errors:
        mod = err["module"]
        if mod not in by_module:
            by_module[mod] = []
        by_module[mod].append(err)

    fixed_count = 0

    for module, module_errors in by_module.items():
        # Find the actual file
        file_path = _find_module_file(module)
        if not file_path:
            continue

        error_summary = "\n".join([
            f"- {e['error']} (when: {e['command']})"
            for e in module_errors[:5]
        ])

        if speak_fn:
            speak_fn(f"Fixing {module}...")

        # Read current code
        try:
            with open(file_path, 'r') as f:
                current_code = f.read()
        except Exception:
            continue

        # Ask AI to fix
        fixed_code = ask_ai_fn(
            f"This Python module has these runtime errors:\n{error_summary}\n\n"
            f"Current code:\n{current_code[:3000]}\n\n"
            f"Fix these specific errors. Return ONLY the complete fixed Python code.",
            use_history=False
        )

        # Clean and validate
        fixed_code = re.sub(r'```\w*\n?', '', fixed_code).strip()

        try:
            import ast
            ast.parse(fixed_code)  # Validate syntax before saving
        except SyntaxError:
            continue  # Don't save broken code

        # Backup and save
        backup = file_path + f".bak_{int(time.time())}"
        with open(backup, 'w') as f:
            f.write(current_code)

        with open(file_path, 'w') as f:
            f.write(fixed_code)

        # Mark errors as fixed
        for err in module_errors:
            err["fixed"] = True
        fixed_count += len(module_errors)

    save_error_db(db)

    msg = f"Self-diagnosis complete! Fixed {fixed_count} errors across {len(by_module)} modules."
    if speak_fn:
        speak_fn(msg)

    log_heal_action("SELF_FIX", "all_modules", msg)
    return msg


def _find_module_file(module_name):
    """Find a module file in the MJ project."""
    search_dirs = [
        os.path.join(MJ_PROJECT_DIR, "brain"),
        os.path.join(MJ_PROJECT_DIR, "commands"),
        os.path.join(MJ_PROJECT_DIR, "voice"),
        os.path.join(MJ_PROJECT_DIR, "utils"),
        os.path.join(MJ_PROJECT_DIR, "vision"),
        os.path.join(MJ_PROJECT_DIR, "security"),
    ]

    # Module name could be "mj_agent" or "commands.mj_agent"
    clean_name = module_name.split(".")[-1]

    for d in search_dirs:
        candidate = os.path.join(d, f"{clean_name}.py")
        if os.path.exists(candidate):
            return candidate

    return None


def start_midnight_self_heal(ask_ai_fn, speak_fn):
    """Start background thread that runs self-diagnosis at midnight."""
    def _loop():
        while True:
            now = datetime.now()
            # Run at midnight
            if now.hour == 0 and now.minute < 5:
                speak_fn("Running nightly self-diagnosis...")
                self_diagnose(ask_ai_fn, speak_fn)
                time.sleep(300)  # Don't run again for 5 min
            time.sleep(60)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print("🌙 Midnight self-heal scheduled")


# ══════════════════════════════════════════════════════════════════════════════
#  📝 HEAL LOG
# ══════════════════════════════════════════════════════════════════════════════

def log_heal_action(action, target, detail):
    log = []
    if os.path.exists(HEAL_LOG):
        try:
            with open(HEAL_LOG) as f:
                log = json.load(f)
        except:
            pass

    log.append({
        "time":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": action,
        "target": target,
        "detail": detail,
    })
    log = log[-200:]

    with open(HEAL_LOG, 'w') as f:
        json.dump(log, f, indent=2)


def get_heal_report():
    """Get summary of all healing actions."""
    if not os.path.exists(HEAL_LOG):
        return "No healing actions logged yet."

    with open(HEAL_LOG) as f:
        log = json.load(f)

    if not log:
        return "No healing actions yet."

    recent = log[-10:]
    lines  = [
        f"[{e['time']}] {e['action']}: {e['target']} — {e['detail']}"
        for e in recent
    ]
    return f"Recent healing actions:\n" + "\n".join(lines)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_self_heal_command(command, speak_fn=None, ask_ai_fn=None):
    """Route self-healing commands."""
    c = command.lower().strip()

    # ── Run file with auto-fix ────────────────────────────────────────────────
    if any(p in c for p in [
        "run and fix", "run file", "run python", "execute and fix",
        "auto fix and run", "run with autofix"
    ]):
        file_match = re.search(r'([a-zA-Z0-9_\-]+\.py)', c)
        if file_match:
            file_path = os.path.join(HOME, "Desktop", file_match.group(1))
            if not os.path.exists(file_path):
                file_path = file_match.group(1)
            if ask_ai_fn and speak_fn:
                success, output = run_file_with_autofix(
                    file_path, ask_ai_fn, speak_fn
                )
                return "Done!" if success else "Could not fix all errors."
        return "Please say the filename. Example: run and fix main.py"

    # ── Fix current file ──────────────────────────────────────────────────────
    elif any(p in c for p in [
        "fix my code", "fix this file", "auto fix", "fix the error",
        "fix and run", "repair my code", "debug and fix"
    ]):
        file_match = re.search(r'([a-zA-Z0-9_\-]+\.\w+)', c)
        if file_match and ask_ai_fn:
            file_path = os.path.join(HOME, "Desktop", file_match.group(1))
            # Get last error from clipboard
            clip, _ = subprocess.run(
                ["xclip", "-selection", "clipboard", "-o"],
                capture_output=True, text=True
            ).stdout, None
            error_text = clip or "Fix any errors in this code"
            if speak_fn and ask_ai_fn:
                fixed, err = auto_fix_code(file_path, error_text, ask_ai_fn, speak_fn)
                return "Fixed!" if fixed else f"Could not fix: {err}"

    # ── Self diagnose ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "self diagnose", "fix yourself", "heal yourself",
        "fix your bugs", "self repair", "diagnose yourself"
    ]):
        if ask_ai_fn:
            return self_diagnose(ask_ai_fn, speak_fn)

    # ── Healing report ────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "healing report", "what did you fix", "self heal report",
        "repair history", "what errors did you fix"
    ]):
        return get_heal_report()

    # ── Screenshot with fallback ──────────────────────────────────────────────
    elif "screenshot" in c:
        path, method = take_screenshot_healed()
        if path:
            return f"Screenshot saved using {method}!"
        return "Could not take screenshot — no screenshot tool found."

    # ── Keyboard mode ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "keyboard mode", "type mode", "switch to keyboard",
        "mic not working", "microphone broken"
    ]):
        if speak_fn:
            switch_to_keyboard_mode(speak_fn)
        return "Switched to keyboard mode."

    elif any(p in c for p in [
        "restore mic", "fix microphone", "mic mode",
        "switch back to voice", "voice mode"
    ]):
        if try_restore_mic():
            return "Microphone restored! Back to voice mode."
        return "Mic still not working. Staying in keyboard mode."

    return None