# commands/mj_whatsapp_reader.py
# MJ — WhatsApp Auto-Read & Smart Reply Module
# Reads incoming messages aloud + generates smart replies

import os
import re
import time
import subprocess
import threading
import json
from datetime import datetime

HOME          = os.path.expanduser("~")
WA_LOG_FILE   = os.path.join(HOME, ".mj_whatsapp_log.json")

_reading_active = False
_last_read_time = 0
_reader_thread  = None


# ══════════════════════════════════════════════════════════════════════════════
#  READ WHATSAPP MESSAGES — using screen capture + OCR
# ══════════════════════════════════════════════════════════════════════════════

def capture_whatsapp_screen():
    """Take a screenshot of just the WhatsApp window."""
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = f"/tmp/mj_wa_{ts}.png"

    # Try to capture only WhatsApp window using wmctrl + import
    try:
        # Get WhatsApp window ID
        result = subprocess.run(
            ["wmctrl", "-l"],
            capture_output=True, text=True
        )
        wa_line = [l for l in result.stdout.split("\n") if "whatsapp" in l.lower()]

        if wa_line:
            win_id = wa_line[0].split()[0]
            subprocess.run(
                ["import", "-window", win_id, path],
                capture_output=True, timeout=5
            )
        else:
            # Fallback: full screenshot
            subprocess.run(["scrot", path], capture_output=True, timeout=5)

        return path if os.path.exists(path) else None
    except Exception:
        subprocess.run(["gnome-screenshot", "-f", path], capture_output=True)
        return path if os.path.exists(path) else None


def extract_messages_from_screen(image_path):
    """Use OCR to extract text from WhatsApp screenshot."""
    try:
        result = subprocess.run(
            ["tesseract", image_path, "stdout", "--psm", "6"],
            capture_output=True, text=True, timeout=10
        )
        return result.stdout.strip()
    except FileNotFoundError:
        return None
    except Exception:
        return None


def parse_whatsapp_messages(ocr_text):
    """
    Parse OCR text to extract sender name and message.
    Returns list of (sender, message) tuples.
    """
    if not ocr_text:
        return []

    messages = []
    lines    = [l.strip() for l in ocr_text.split("\n") if l.strip()]

    # Common WhatsApp message patterns from OCR
    for i, line in enumerate(lines):
        # Skip timestamps, UI elements
        if re.match(r'^\d{1,2}:\d{2}', line):
            continue
        if any(ui in line.lower() for ui in [
            "type a message", "search", "unread", "favourites",
            "groups", "archived", "online", "typing"
        ]):
            continue

        # If line looks like a message (not a name)
        if len(line) > 5 and not line.isupper():
            # Check if previous line could be a sender name
            if i > 0:
                prev = lines[i-1].strip()
                if (len(prev) < 30 and prev.replace(" ", "").isalpha()):
                    messages.append((prev, line))
                else:
                    messages.append(("Someone", line))

    return messages[:5]  # Return last 5 messages max


def load_wa_log():
    """Load log of already-read messages."""
    if os.path.exists(WA_LOG_FILE):
        try:
            with open(WA_LOG_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"read_messages": []}


def save_wa_log(log):
    with open(WA_LOG_FILE, "w") as f:
        json.dump(log, f, indent=2)


def read_latest_whatsapp_message(speak_fn, ask_ai_fn=None):
    """
    Capture WhatsApp screen, OCR it, speak the latest message.
    If ask_ai_fn provided, also suggest a reply.
    """
    # Make sure WhatsApp is open
    check = subprocess.run(
        ["pgrep", "-f", "whatsapp"],
        capture_output=True, text=True
    )
    if check.returncode != 0:
        return "WhatsApp is not open. Say 'open whatsapp' first."

    screen = capture_whatsapp_screen()
    if not screen:
        return "Could not capture WhatsApp screen."

    text = extract_messages_from_screen(screen)
    if not text:
        return "Could not read WhatsApp messages. Make sure tesseract is installed."

    messages = parse_whatsapp_messages(text)
    if not messages:
        return "No new messages found on screen."

    log     = load_wa_log()
    already = set(log.get("read_messages", []))
    new_msgs = [(s, m) for s, m in messages if m not in already]

    if not new_msgs:
        return "No new unread messages."

    # Speak new messages
    for sender, message in new_msgs[:3]:
        speak_fn(f"Message from {sender}: {message}")
        time.sleep(0.5)
        log["read_messages"].append(message)

    # Keep log size manageable
    log["read_messages"] = log["read_messages"][-50:]
    save_wa_log(log)

    # Suggest reply if AI available
    if ask_ai_fn and new_msgs:
        last_sender, last_msg = new_msgs[-1]
        suggestion = ask_ai_fn(
            f"{last_sender} sent: '{last_msg}'. "
            f"Suggest ONE short natural reply in 1 sentence. "
            f"Just the reply text, nothing else.",
            use_history=False
        )
        speak_fn(f"Suggested reply: {suggestion}")
        return f"Read {len(new_msgs)} message(s). Suggested reply: {suggestion}"

    return f"Read {len(new_msgs)} new message(s)."


# ══════════════════════════════════════════════════════════════════════════════
#  SMART REPLY — generate contextual WhatsApp replies
# ══════════════════════════════════════════════════════════════════════════════

def generate_smart_reply(sender, message, ask_ai_fn, tone="friendly"):
    """
    Generate a smart WhatsApp reply using AI.
    tone: friendly, formal, funny, short
    """
    tone_hints = {
        "friendly": "casual and warm like texting a friend",
        "formal":   "polite and professional",
        "funny":    "funny and light-hearted with a joke if natural",
        "short":    "very short, 1-5 words maximum",
    }
    tone_desc = tone_hints.get(tone, tone_hints["friendly"])

    reply = ask_ai_fn(
        f"Generate a WhatsApp reply to this message from {sender}: '{message}'\n"
        f"Tone: {tone_desc}\n"
        f"Return ONLY the reply text — no quotes, no explanation, just the message.",
        use_history=False
    )
    return reply.strip()


def reply_to_whatsapp(sender, message, ask_ai_fn, speak_fn, tone="friendly"):
    """
    Generate reply + send it via WhatsApp automation.
    Confirms with user before sending.
    """
    from commands.system_tasks import send_whatsapp_message

    reply = generate_smart_reply(sender, message, ask_ai_fn, tone)

    # Tell user what MJ plans to send
    speak_fn(f"I'll send this to {sender}: {reply}. Say 'yes send it' to confirm.")
    return f"Ready to send: '{reply}' — confirm to proceed."


# ══════════════════════════════════════════════════════════════════════════════
#  AUTO-READ MODE — background thread reads new messages automatically
# ══════════════════════════════════════════════════════════════════════════════

def start_whatsapp_reader(speak_fn, ask_ai_fn=None, interval_seconds=30):
    """
    Start background thread that auto-reads new WhatsApp messages.
    Checks every `interval_seconds` seconds.
    """
    global _reading_active, _reader_thread

    if _reading_active:
        return "WhatsApp auto-read is already running."

    _reading_active = True

    def _loop():
        global _reading_active
        speak_fn("WhatsApp auto-read started. I'll tell you when new messages arrive.")

        while _reading_active:
            try:
                # Only check if WhatsApp is open
                check = subprocess.run(
                    ["pgrep", "-f", "whatsapp"],
                    capture_output=True, text=True
                )
                if check.returncode == 0:
                    result = read_latest_whatsapp_message(speak_fn, ask_ai_fn)
                    if result and "Read" in result and "0" not in result:
                        print(f"[WhatsApp Reader]: {result}")
            except Exception as e:
                print(f"[WhatsApp Reader error]: {e}")

            time.sleep(interval_seconds)

    _reader_thread = threading.Thread(target=_loop, daemon=True)
    _reader_thread.start()
    return "WhatsApp auto-read started. I'll alert you when new messages come in."


def stop_whatsapp_reader():
    global _reading_active
    _reading_active = False
    return "WhatsApp auto-read stopped."


# ══════════════════════════════════════════════════════════════════════════════
#  COMMAND ROUTER
# ══════════════════════════════════════════════════════════════════════════════

_pending_reply = None  # stores (sender, message) waiting for confirmation

def handle_whatsapp_reader_command(command, speak_fn=None, ask_ai_fn=None):
    """Route WhatsApp reading commands. Returns response or None."""
    global _pending_reply

    c = command.lower().strip()

    # ── Read latest messages ──────────────────────────────────────────────────
    if any(p in c for p in [
        "read whatsapp", "read messages", "check whatsapp",
        "any messages", "new messages", "whatsapp messages",
        "who messaged", "read my whatsapp", "check messages"
    ]):
        if speak_fn:
            return read_latest_whatsapp_message(speak_fn, ask_ai_fn)

    # ── Smart reply ───────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "reply to", "smart reply", "suggest reply",
        "what should i reply", "reply suggestion"
    ]):
        if ask_ai_fn and speak_fn:
            # Extract sender from command
            m = re.search(r"reply\s+to\s+(\w+)", c)
            sender = m.group(1).title() if m else "them"

            # Get tone
            tone = "friendly"
            if "formal" in c:   tone = "formal"
            if "funny" in c:    tone = "funny"
            if "short" in c:    tone = "short"

            result = read_latest_whatsapp_message(speak_fn, ask_ai_fn)
            return result

    # ── Start auto-read ───────────────────────────────────────────────────────
    elif any(p in c for p in [
        "start reading whatsapp", "auto read whatsapp",
        "monitor whatsapp", "watch whatsapp", "notify whatsapp"
    ]):
        if speak_fn:
            return start_whatsapp_reader(speak_fn, ask_ai_fn)

    # ── Stop auto-read ────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "stop reading whatsapp", "stop whatsapp reader",
        "stop monitoring whatsapp", "disable whatsapp reader"
    ]):
        return stop_whatsapp_reader()

    # ── Confirm send pending reply ────────────────────────────────────────────
    elif any(p in c for p in ["yes send it", "send it", "confirm send", "haan bhej"]):
        if _pending_reply:
            sender, reply = _pending_reply
            from commands.system_tasks import send_whatsapp_message
            result = send_whatsapp_message(sender, reply)
            _pending_reply = None
            return result
        return "No reply pending to send."

    return None