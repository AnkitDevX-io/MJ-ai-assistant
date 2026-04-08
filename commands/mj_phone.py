# commands/mj_phone.py
# MJ — Phone Integration Module
# 1. Send SMS by voice
# 2. Read phone notifications
# 3. Sync contacts
# 4. Control hotspot
# Uses ADB wireless — no USB needed!

import os
import re
import json
import time
import subprocess
import threading
from datetime import datetime

HOME          = os.path.expanduser("~")
CONTACTS_FILE = os.path.join(HOME, ".mj_phone_contacts.json")
PHONE_LOG     = os.path.join(HOME, ".mj_phone_log.json")

# Your phone's ADB address — auto-detected or hardcoded
PHONE_IP      = "10.44.212.189"
PHONE_PORT    = "44489"
PHONE_ID      = f"{PHONE_IP}:{PHONE_PORT}"


# ══════════════════════════════════════════════════════════════════════════════
#  ADB HELPER — core function for all phone commands
# ══════════════════════════════════════════════════════════════════════════════

def _adb(args, timeout=15):
    """Run ADB command and return output."""
    cmd = ["adb", "-s", PHONE_ID] + args
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
        return result.stdout.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "Timeout", -1
    except Exception as e:
        return str(e), -1


def is_phone_connected():
    """Check if phone is connected via ADB."""
    out, code = _adb(["get-state"])
    return "device" in out


def reconnect_phone():
    """Try to reconnect if connection dropped."""
    subprocess.run(
        ["adb", "connect", PHONE_ID],
        capture_output=True, timeout=10
    )
    return is_phone_connected()


def ensure_connected(speak_fn=None):
    """Make sure phone is connected before any operation."""
    if is_phone_connected():
        return True
    if speak_fn:
        speak_fn("Phone disconnected. Trying to reconnect...")
    if reconnect_phone():
        if speak_fn:
            speak_fn("Phone reconnected!")
        return True
    if speak_fn:
        speak_fn("Could not connect to phone. Make sure WiFi is on and Wireless Debugging is enabled.")
    return False


# ══════════════════════════════════════════════════════════════════════════════
#  📱 1. SEND SMS BY VOICE
# ══════════════════════════════════════════════════════════════════════════════

def get_contact_number(name):
    """Look up phone number from saved contacts."""
    contacts = load_contacts()
    name_lower = name.lower()

    # Exact match first
    for contact in contacts:
        if contact["name"].lower() == name_lower:
            return contact["number"]

    # Partial match
    for contact in contacts:
        if name_lower in contact["name"].lower():
            return contact["number"]

    return None


def send_sms(number_or_name, message, speak_fn=None):
    """
    Send SMS using ADB.
    'MJ send SMS to Prachi saying I miss you'
    """
    if not ensure_connected(speak_fn):
        return "Phone not connected."

    # Resolve name to number
    number = number_or_name
    if not number_or_name.replace("+", "").replace(" ", "").isdigit():
        resolved = get_contact_number(number_or_name)
        if resolved:
            number = resolved
            print(f"[Phone]: Resolved {number_or_name} → {number}")
        else:
            return (
                f"Contact '{number_or_name}' not found. "
                f"Say 'sync contacts' first or use the phone number directly."
            )

    # Escape message for shell
    safe_msg = message.replace("'", "\\'").replace('"', '\\"')

    # Use ADB to send SMS via Android intent
    out, code = _adb([
        "shell", "am", "start",
        "-a", "android.intent.action.SENDTO",
        "-d", f"smsto:{number}",
        "--es", "sms_body", safe_msg,
        "--ez", "exit_on_sent", "true"
    ])

    if code == 0:
        # Auto-send by simulating send button tap
        time.sleep(2)
        # Tap the send button (coordinates vary by phone — use input keyevent)
        _adb(["shell", "input", "keyevent", "66"])  # KEYCODE_ENTER
        time.sleep(1)

        log_phone_action("SMS_SENT", f"To: {number}, Message: {message[:50]}")
        if speak_fn:
            speak_fn(f"SMS sent to {number_or_name}!")
        return f"SMS sent to {number_or_name}: {message}"
    else:
        return f"Failed to send SMS: {out}"


# ══════════════════════════════════════════════════════════════════════════════
#  🔔 2. READ PHONE NOTIFICATIONS
# ══════════════════════════════════════════════════════════════════════════════

_notif_monitor_active = False
_last_notifications   = set()


def get_notifications():
    """
    Read current phone notifications using ADB dumpsys.
    Returns list of (app, title, text) tuples.
    """
    out, code = _adb([
        "shell", "dumpsys", "notification", "--noredact"
    ], timeout=20)

    if code != 0:
        return []

    notifications = []
    current_pkg   = None
    current_title = None
    current_text  = None

    for line in out.split("\n"):
        line = line.strip()

        # Package name
        pkg_match = re.search(r"pkg=(\S+)", line)
        if pkg_match:
            current_pkg = pkg_match.group(1)

        # Title
        title_match = re.search(r"android\.title=([^\n|]+)", line)
        if title_match:
            current_title = title_match.group(1).strip()

        # Text
        text_match = re.search(r"android\.text=([^\n|]+)", line)
        if text_match:
            current_text = text_match.group(1).strip()

        # When we have all 3 — save notification
        if current_pkg and current_title and current_text:
            # Clean up app name
            app_name = current_pkg.split(".")[-1].replace("_", " ").title()
            notifications.append((app_name, current_title, current_text))
            current_title = None
            current_text  = None

    # Deduplicate
    seen = set()
    unique = []
    for n in notifications:
        key = f"{n[0]}{n[1]}{n[2]}"
        if key not in seen:
            seen.add(key)
            unique.append(n)

    return unique[:10]  # return top 10


def read_notifications_aloud(speak_fn, filter_app=None):
    """Read phone notifications aloud."""
    if not ensure_connected(speak_fn):
        return "Phone not connected."

    speak_fn("Checking your phone notifications...")
    notifs = get_notifications()

    if not notifs:
        return "No notifications found on your phone."

    # Filter by app if specified
    if filter_app:
        notifs = [n for n in notifs if filter_app.lower() in n[0].lower()]
        if not notifs:
            return f"No notifications from {filter_app}."

    count = len(notifs)
    speak_fn(f"You have {count} notification{'s' if count > 1 else ''}.")

    for app, title, text in notifs[:5]:
        speak_fn(f"From {app}: {title} — {text[:80]}")
        time.sleep(0.3)

    log_phone_action("NOTIFS_READ", f"Read {count} notifications")
    return f"Read {count} notifications."


def start_notification_monitor(speak_fn, interval=30):
    """
    Background thread — monitors new notifications.
    Announces new ones as they arrive.
    """
    global _notif_monitor_active, _last_notifications

    if _notif_monitor_active:
        return "Notification monitor already running."

    _notif_monitor_active = True

    def _loop():
        global _notif_monitor_active, _last_notifications

        speak_fn("Phone notification monitor started. I'll tell you when new notifications arrive.")

        while _notif_monitor_active:
            try:
                if not is_phone_connected():
                    reconnect_phone()
                    time.sleep(interval)
                    continue

                notifs  = get_notifications()
                current = set(f"{n[0]}{n[1]}{n[2]}" for n in notifs)
                new     = current - _last_notifications

                if new and _last_notifications:
                    # Find the actual new notification details
                    for n in notifs:
                        key = f"{n[0]}{n[1]}{n[2]}"
                        if key in new:
                            app, title, text = n
                            speak_fn(
                                f"New notification from {app}: "
                                f"{title} — {text[:60]}"
                            )

                _last_notifications = current

            except Exception as e:
                print(f"[Notif monitor error]: {e}")

            time.sleep(interval)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return "Notification monitor started."


def stop_notification_monitor():
    global _notif_monitor_active
    _notif_monitor_active = False
    return "Notification monitor stopped."


# ══════════════════════════════════════════════════════════════════════════════
#  👥 3. SYNC CONTACTS
# ══════════════════════════════════════════════════════════════════════════════

def load_contacts():
    if os.path.exists(CONTACTS_FILE):
        try:
            with open(CONTACTS_FILE) as f:
                return json.load(f)
        except:
            pass
    return []


def save_contacts(contacts):
    with open(CONTACTS_FILE, "w") as f:
        json.dump(contacts, f, indent=2)


def sync_contacts(speak_fn=None):
    """
    Sync contacts from phone using ADB content provider.
    Saves to ~/.mj_phone_contacts.json for quick lookup.
    """
    if not ensure_connected(speak_fn):
        return "Phone not connected."

    if speak_fn:
        speak_fn("Syncing contacts from your phone. This takes a moment...")

    out, code = _adb([
        "shell", "content", "query",
        "--uri", "content://com.android.contacts/data/phones",
        "--projection", "display_name:data1"
    ], timeout=30)

    if code != 0 or not out:
        return "Could not read contacts. Make sure contacts permission is granted."

    contacts = []
    for line in out.split("\n"):
        if "display_name=" in line and "data1=" in line:
            name_match   = re.search(r"display_name=([^,\n]+)", line)
            number_match = re.search(r"data1=([^,\n]+)", line)
            if name_match and number_match:
                name   = name_match.group(1).strip()
                number = number_match.group(1).strip()
                # Clean number
                number = re.sub(r"[^\d+]", "", number)
                if name and number and len(number) >= 10:
                    contacts.append({"name": name, "number": number})

    # Deduplicate by number
    seen    = set()
    unique  = []
    for c in contacts:
        if c["number"] not in seen:
            seen.add(c["number"])
            unique.append(c)

    save_contacts(unique)
    log_phone_action("CONTACTS_SYNCED", f"Synced {len(unique)} contacts")

    msg = f"Synced {len(unique)} contacts from your phone!"
    if speak_fn:
        speak_fn(msg)
    return msg


def find_contact(name):
    """Find a contact by name — fuzzy match."""
    contacts  = load_contacts()
    name_lower= name.lower()

    results = []
    for c in contacts:
        if name_lower in c["name"].lower():
            results.append(c)

    return results


def list_contacts(query=None):
    """List saved contacts, optionally filtered."""
    contacts = load_contacts()
    if not contacts:
        return "No contacts synced yet. Say 'sync contacts' first."

    if query:
        contacts = [c for c in contacts if query.lower() in c["name"].lower()]

    if not contacts:
        return f"No contacts found matching '{query}'."

    lines = [f"{c['name']}: {c['number']}" for c in contacts[:10]]
    return f"Found {len(contacts)} contact(s):\n" + "\n".join(lines)


def add_manual_contact(name, number):
    """Add a contact manually."""
    contacts = load_contacts()
    contacts.append({"name": name, "number": number})
    save_contacts(contacts)
    return f"Contact saved: {name} — {number}"


# ══════════════════════════════════════════════════════════════════════════════
#  📶 4. CONTROL PHONE HOTSPOT
# ══════════════════════════════════════════════════════════════════════════════

def enable_hotspot(speak_fn=None):
    """Turn on phone hotspot via ADB."""
    if not ensure_connected(speak_fn):
        return "Phone not connected."

    # Enable tethering via settings put
    out, code = _adb([
        "shell", "cmd", "connectivity", "tether", "enable", "wifi"
    ])

    if code == 0:
        log_phone_action("HOTSPOT_ON", "Enabled hotspot")
        msg = "Hotspot turned on!"
        if speak_fn:
            speak_fn(msg)
        return msg

    # Fallback — open hotspot settings
    _adb([
        "shell", "am", "start",
        "-a", "android.settings.WIRELESS_SETTINGS"
    ])
    return "Opened hotspot settings on your phone."


def disable_hotspot(speak_fn=None):
    """Turn off phone hotspot via ADB."""
    if not ensure_connected(speak_fn):
        return "Phone not connected."

    out, code = _adb([
        "shell", "cmd", "connectivity", "tether", "disable", "wifi"
    ])

    if code == 0:
        log_phone_action("HOTSPOT_OFF", "Disabled hotspot")
        msg = "Hotspot turned off!"
        if speak_fn:
            speak_fn(msg)
        return msg

    return "Could not control hotspot. Try manually."


def get_hotspot_status():
    """Check if hotspot is currently active."""
    out, code = _adb(["shell", "dumpsys", "wifi"])
    if "hotspot" in out.lower() or "softap" in out.lower():
        if "started" in out.lower() or "enabled" in out.lower():
            return "Hotspot is ON."
    return "Hotspot is OFF."


def get_phone_battery():
    """Get phone battery level."""
    if not is_phone_connected():
        return "Phone not connected."
    out, _ = _adb(["shell", "dumpsys", "battery"])
    level_match = re.search(r"level:\s*(\d+)", out)
    status_match = re.search(r"status:\s*(\d+)", out)
    if level_match:
        level  = level_match.group(1)
        status = "charging" if status_match and status_match.group(1) == "2" else "not charging"
        return f"Phone battery: {level}%, {status}."
    return "Could not read phone battery."


def get_phone_info():
    """Get general phone info."""
    if not is_phone_connected():
        return "Phone not connected."

    model_out, _ = _adb(["shell", "getprop", "ro.product.model"])
    android_out, _= _adb(["shell", "getprop", "ro.build.version.release"])
    battery       = get_phone_battery()

    return (
        f"Phone: {model_out.strip()}, "
        f"Android {android_out.strip()}, "
        f"{battery}"
    )


def take_phone_screenshot(speak_fn=None):
    """Take screenshot on phone and pull to laptop."""
    if not ensure_connected(speak_fn):
        return "Phone not connected."

    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    phone_path  = f"/sdcard/mj_screenshot_{ts}.png"
    laptop_path = os.path.join(os.path.expanduser("~"), "Pictures", f"phone_screenshot_{ts}.png")

    _adb(["shell", "screencap", "-p", phone_path])
    time.sleep(1)
    _adb(["pull", phone_path, laptop_path])
    _adb(["shell", "rm", phone_path])

    if os.path.exists(laptop_path):
        msg = f"Phone screenshot saved to Pictures folder."
        if speak_fn:
            speak_fn(msg)
        return msg
    return "Screenshot failed."


def open_phone_app(app_name):
    """Open an app on phone by name."""
    if not is_phone_connected():
        return "Phone not connected."

    APP_PACKAGES = {
        "whatsapp":  "com.whatsapp",
        "instagram": "com.instagram.android",
        "youtube":   "com.google.android.youtube",
        "camera":    "com.android.camera",
        "settings":  "com.android.settings",
        "chrome":    "com.android.chrome",
        "maps":      "com.google.android.apps.maps",
        "spotify":   "com.spotify.music",
        "telegram":  "org.telegram.messenger",
        "gmail":     "com.google.android.gm",
        "photos":    "com.google.android.apps.photos",
        "calculator":"com.android.calculator2",
        "clock":     "com.android.deskclock",
        "files":     "com.android.documentsui",
    }

    pkg = APP_PACKAGES.get(app_name.lower())
    if not pkg:
        return f"Don't know the package for {app_name}. Try adding it manually."

    out, code = _adb([
        "shell", "monkey", "-p", pkg,
        "-c", "android.intent.category.LAUNCHER", "1"
    ])
    return f"Opened {app_name} on phone." if code == 0 else f"Could not open {app_name}."


def lock_phone():
    """Lock the phone screen."""
    _adb(["shell", "input", "keyevent", "26"])
    return "Phone screen locked."


def unlock_phone():
    """Wake and unlock phone screen."""
    _adb(["shell", "input", "keyevent", "224"])  # wake
    time.sleep(0.5)
    _adb(["shell", "input", "swipe", "500", "1800", "500", "900"])  # swipe up
    return "Phone screen woken up."


# ══════════════════════════════════════════════════════════════════════════════
#  📋 PHONE ACTION LOG
# ══════════════════════════════════════════════════════════════════════════════

def log_phone_action(action, detail):
    log = []
    if os.path.exists(PHONE_LOG):
        try:
            with open(PHONE_LOG) as f:
                log = json.load(f)
        except:
            pass
    log.append({
        "time":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": action,
        "detail": detail
    })
    log = log[-200:]
    with open(PHONE_LOG, "w") as f:
        json.dump(log, f, indent=2)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_phone_command(command, speak_fn=None, ask_ai_fn=None):
    """Route all phone commands. Returns response or None."""
    c = command.lower().strip()

    # ── SMS ───────────────────────────────────────────────────────────────────
    if any(p in c for p in [
        "send sms", "send text", "text message to",
        "sms to", "send a text"
    ]):
        # "send SMS to Prachi saying hello"
        m = re.search(
            r"(?:send\s+)?(?:sms|text|message)\s+(?:to\s+)?(\w+)\s+"
            r"(?:saying|that|:\s*)?(.+)",
            c, re.IGNORECASE
        )
        if m:
            return send_sms(m.group(1).strip(), m.group(2).strip(), speak_fn)
        return "Say: 'send SMS to Prachi saying hello'"

    # ── Notifications ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "phone notifications", "read notifications",
        "check notifications", "my notifications",
        "what's on my phone", "phone alerts"
    ]):
        return read_notifications_aloud(speak_fn)

    elif any(p in c for p in [
        "whatsapp notifications", "instagram notifications",
        "gmail notifications"
    ]):
        app = "whatsapp" if "whatsapp" in c else \
              "instagram" if "instagram" in c else "gmail"
        return read_notifications_aloud(speak_fn, filter_app=app)

    elif any(p in c for p in [
        "start notification monitor", "monitor notifications",
        "watch phone notifications", "notify me from phone"
    ]):
        return start_notification_monitor(speak_fn)

    elif any(p in c for p in [
        "stop notification monitor", "stop phone notifications"
    ]):
        return stop_notification_monitor()

    # ── Contacts ──────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "sync contacts", "import contacts",
        "load contacts from phone", "get contacts"
    ]):
        return sync_contacts(speak_fn)

    elif any(p in c for p in ["find contact", "search contact", "contact number"]):
        m = re.search(r"(?:find|search|contact)\s+(?:contact\s+)?(\w+)", c)
        if m:
            results = find_contact(m.group(1))
            if results:
                return "\n".join([f"{r['name']}: {r['number']}" for r in results])
            return f"Contact '{m.group(1)}' not found."

    elif any(p in c for p in ["list contacts", "show contacts", "my contacts"]):
        return list_contacts()

    elif any(p in c for p in ["add contact", "save contact", "new contact"]):
        m = re.search(r"(?:add|save)\s+contact\s+(\w+)\s+(\d+)", c)
        if m:
            return add_manual_contact(m.group(1), m.group(2))
        return "Say: 'add contact Prachi 9876543210'"

    # ── Hotspot ───────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "turn on hotspot", "enable hotspot",
        "hotspot on", "start hotspot"
    ]):
        return enable_hotspot(speak_fn)

    elif any(p in c for p in [
        "turn off hotspot", "disable hotspot",
        "hotspot off", "stop hotspot"
    ]):
        return disable_hotspot(speak_fn)

    elif any(p in c for p in ["hotspot status", "is hotspot on"]):
        return get_hotspot_status()

    # ── Phone info ────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "phone battery", "phone charge",
        "how much battery phone"
    ]):
        return get_phone_battery()

    elif any(p in c for p in ["phone info", "phone status", "about my phone"]):
        return get_phone_info()

    # ── Phone control ─────────────────────────────────────────────────────────
    elif any(p in c for p in ["phone screenshot", "screenshot phone", "capture phone"]):
        return take_phone_screenshot(speak_fn)

    elif any(p in c for p in ["lock phone", "lock my phone"]):
        return lock_phone()

    elif any(p in c for p in ["unlock phone", "wake phone", "wake my phone"]):
        return unlock_phone()

    elif any(p in c for p in ["open on phone", "open phone app"]):
        m = re.search(r"open\s+(\w+)\s+(?:on\s+)?phone", c)
        if m:
            return open_phone_app(m.group(1))

    # ── Check connection ──────────────────────────────────────────────────────
    elif any(p in c for p in [
        "phone connected", "is phone connected",
        "connect phone", "phone connection"
    ]):
        if is_phone_connected():
            return "Yes bro, your phone is connected!"
        else:
            return reconnect_phone() and "Phone reconnected!" or "Phone not connected."

    return None