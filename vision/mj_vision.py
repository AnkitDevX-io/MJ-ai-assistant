# vision/mj_vision.py
# MJ — Computer Vision Module
# 1. Live screen watching — "Bro you've been on Instagram for 45 mins"
# 2. Read handwritten notes from camera
# 3. Scan QR codes by voice
# 4. Detect if you look tired/stressed from webcam

import os
import re
import cv2
import time
import threading
import subprocess
import numpy as np
from datetime import datetime, timedelta

HOME         = os.path.expanduser("~")
VISION_LOG   = os.path.join(HOME, ".mj_vision_log.json")
PHOTOS_DIR   = os.path.join(HOME, "Pictures", "MJ")
os.makedirs(PHOTOS_DIR, exist_ok=True)

import json

def _load_vision_log():
    if os.path.exists(VISION_LOG):
        try:
            with open(VISION_LOG) as f:
                return json.load(f)
        except:
            pass
    return {"app_usage": {}, "mood_history": [], "sessions": []}

def _save_vision_log(data):
    with open(VISION_LOG, "w") as f:
        json.dump(data, f, indent=2)


# ══════════════════════════════════════════════════════════════════════════════
#  👁️ 1. LIVE SCREEN WATCHING
# ══════════════════════════════════════════════════════════════════════════════

_screen_watch_active = False
_app_timers          = {}   # {app_name: start_time}
_app_durations       = {}   # {app_name: total_seconds}

# Apps MJ should warn about if used too long
DISTRACTION_APPS = {
    "instagram":  30,   # warn after 30 mins
    "youtube":    45,   # warn after 45 mins
    "facebook":   20,
    "twitter":    20,
    "reddit":     25,
    "netflix":    60,
    "hotstar":    60,
    "reels":      15,
}

# Productive apps — MJ praises these
PRODUCTIVE_APPS = [
    "code", "vscode", "terminal", "python", "jupyter",
    "pycharm", "intellij", "android studio", "figma"
]


def get_active_window_name():
    """Get the currently focused window/app name."""
    try:
        result = subprocess.run(
            ["xdotool", "getactivewindow", "getwindowname"],
            capture_output=True, text=True, timeout=3
        )
        return result.stdout.strip().lower()
    except Exception:
        try:
            result = subprocess.run(
                ["wmctrl", "-a", ":ACTIVE:"],
                capture_output=True, text=True
            )
            return result.stdout.strip().lower()
        except:
            return ""


def _get_app_category(window_name):
    """Categorize the window as distraction/productive/neutral."""
    w = window_name.lower()
    for app in DISTRACTION_APPS:
        if app in w:
            return "distraction", app
    for app in PRODUCTIVE_APPS:
        if app in w:
            return "productive", app
    return "neutral", w[:30]


def start_screen_watch(speak_fn):
    """
    Background thread — watches what app is active.
    Warns if distraction app used too long.
    Praises productive work.
    """
    global _screen_watch_active, _app_timers, _app_durations

    if _screen_watch_active:
        return "Screen watching is already running."

    _screen_watch_active = True

    def _loop():
        global _screen_watch_active, _app_timers, _app_durations
        last_window   = ""
        last_praise   = {}
        check_interval = 60  # check every 60 seconds

        speak_fn("Screen watch started. I'll keep an eye on what you're doing.")

        while _screen_watch_active:
            try:
                window = get_active_window_name()
                if not window:
                    time.sleep(check_interval)
                    continue

                category, app = _get_app_category(window)
                now = time.time()

                # Track time per app
                if app != last_window:
                    # New app — start timer
                    if last_window and last_window in _app_timers:
                        elapsed = now - _app_timers[last_window]
                        _app_durations[last_window] = \
                            _app_durations.get(last_window, 0) + elapsed

                    _app_timers[app] = now
                    last_window = app

                # Check distraction time
                if category == "distraction" and app in _app_timers:
                    elapsed_mins = (now - _app_timers[app]) / 60
                    limit        = DISTRACTION_APPS.get(app, 30)

                    if elapsed_mins >= limit:
                        speak_fn(
                            f"Bro you've been on {app} for "
                            f"{int(elapsed_mins)} minutes. "
                            f"Take a break or get back to work yaar!"
                        )
                        # Reset timer so it warns again after another full period
                        _app_timers[app] = now

                # Praise productive work every 30 mins
                elif category == "productive":
                    elapsed_mins = (now - _app_timers.get(app, now)) / 60
                    last_p       = last_praise.get(app, 0)
                    if elapsed_mins >= 30 and (now - last_p) > 1800:
                        speak_fn(
                            f"Bro you've been coding for "
                            f"{int(elapsed_mins)} minutes straight. "
                            f"That's amazing yaar! Take a 5 min break."
                        )
                        last_praise[app] = now

                # Save to log periodically
                _save_app_usage()

            except Exception as e:
                print(f"[Screen watch error]: {e}")

            time.sleep(check_interval)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return "Screen watch started."


def _save_app_usage():
    """Save app usage to log."""
    log = _load_vision_log()
    today = datetime.now().strftime("%Y-%m-%d")
    if today not in log["app_usage"]:
        log["app_usage"][today] = {}
    for app, duration in _app_durations.items():
        log["app_usage"][today][app] = \
            log["app_usage"][today].get(app, 0) + duration
    _save_vision_log(log)


def stop_screen_watch():
    global _screen_watch_active
    _screen_watch_active = False
    return "Screen watching stopped."


def get_screen_usage_report(speak_fn=None):
    """How did you spend your screen time today?"""
    log   = _load_vision_log()
    today = datetime.now().strftime("%Y-%m-%d")
    usage = log["app_usage"].get(today, {})

    # Also include current session
    for app, start in _app_timers.items():
        elapsed = time.time() - start
        usage[app] = usage.get(app, 0) + elapsed

    if not usage:
        return "No screen usage data for today yet."

    # Sort by time
    sorted_usage = sorted(usage.items(), key=lambda x: x[1], reverse=True)
    total        = sum(usage.values())

    lines = [f"Today's screen time ({int(total/60)} mins total):"]
    for app, secs in sorted_usage[:5]:
        mins = int(secs / 60)
        pct  = int((secs / total) * 100) if total > 0 else 0
        lines.append(f"  {app}: {mins} mins ({pct}%)")

    report = "\n".join(lines)
    if speak_fn:
        # Speak summary only
        top_app  = sorted_usage[0][0] if sorted_usage else "nothing"
        top_mins = int(sorted_usage[0][1] / 60) if sorted_usage else 0
        speak_fn(
            f"Today you spent most time on {top_app} — "
            f"{top_mins} minutes out of {int(total/60)} total."
        )
    return report


# ══════════════════════════════════════════════════════════════════════════════
#  📝 2. READ HANDWRITTEN NOTES FROM CAMERA
# ══════════════════════════════════════════════════════════════════════════════

def capture_from_webcam(duration_ms=100):
    """Capture a single frame from webcam."""
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        return None
    time.sleep(0.5)  # let camera warm up
    ret, frame = cap.read()
    cap.release()
    return frame if ret else None


def read_handwritten_notes(speak_fn, ask_ai_fn=None):
    """
    Open camera → capture image → OCR → read aloud.
    'MJ read my notes'
    """
    speak_fn("Opening camera. Hold your notes up clearly.")
    time.sleep(1.5)

    frame = capture_from_webcam()
    if frame is None:
        return "Camera not available. Check if it's connected."

    # Save captured image
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(PHOTOS_DIR, f"notes_{ts}.jpg")
    cv2.imwrite(path, frame)

    # Preprocess for better OCR
    gray    = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    # Increase contrast
    clahe   = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    enhanced= clahe.apply(gray)
    # Threshold
    _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    proc_path = os.path.join(PHOTOS_DIR, f"notes_proc_{ts}.jpg")
    cv2.imwrite(proc_path, thresh)

    # OCR with tesseract
    try:
        result = subprocess.run(
            ["tesseract", proc_path, "stdout", "--psm", "6", "--oem", "3"],
            capture_output=True, text=True, timeout=15
        )
        text = result.stdout.strip()

        if not text or len(text) < 5:
            # Try with different PSM
            result2 = subprocess.run(
                ["tesseract", proc_path, "stdout", "--psm", "11"],
                capture_output=True, text=True, timeout=15
            )
            text = result2.stdout.strip()

        if not text:
            return "Couldn't read the notes. Make sure the handwriting is clear and well-lit."

        speak_fn(f"I can read: {text[:300]}")

        # If AI available, summarize
        if ask_ai_fn and len(text) > 50:
            summary = ask_ai_fn(
                f"Summarize these notes in 2 sentences: {text}",
                use_history=False
            )
            speak_fn(f"Summary: {summary}")

        return f"Notes read: {text[:200]}"

    except FileNotFoundError:
        return "Tesseract not installed. Run: sudo apt install tesseract-ocr"
    except Exception as e:
        return f"OCR error: {e}"


# ══════════════════════════════════════════════════════════════════════════════
#  📷 3. SCAN QR CODES
# ══════════════════════════════════════════════════════════════════════════════

def scan_qr_code(speak_fn):
    """
    Open camera → detect QR code → read content aloud → open if URL.
    'MJ scan this QR code'
    """
    speak_fn("Opening camera. Hold the QR code up to the camera.")
    time.sleep(1)

    cap      = cv2.VideoCapture(0)
    detector = cv2.QRCodeDetector()

    if not cap.isOpened():
        return "Camera not available."

    speak_fn("Scanning... hold steady.")
    found   = False
    timeout = time.time() + 10  # 10 second timeout

    while time.time() < timeout:
        ret, frame = cap.read()
        if not ret:
            break

        data, bbox, _ = detector.detectAndDecode(frame)

        if data:
            cap.release()
            found = True
            speak_fn(f"QR code found! Content: {data[:100]}")

            # If it's a URL — open it
            if data.startswith("http://") or data.startswith("https://"):
                speak_fn("It's a link. Opening in browser.")
                import webbrowser
                webbrowser.open(data)
                return f"QR code URL opened: {data}"

            # If it's a UPI payment link
            elif data.startswith("upi://"):
                speak_fn(f"This is a UPI payment link. {data}")
                return f"UPI QR detected: {data}"

            return f"QR code content: {data}"

    cap.release()
    if not found:
        return "No QR code detected. Make sure it's well-lit and clearly visible."


# ══════════════════════════════════════════════════════════════════════════════
#  😴 4. DETECT TIRED/STRESSED FROM WEBCAM
# ══════════════════════════════════════════════════════════════════════════════

# Haar cascades for face/eye detection (built into OpenCV)
FACE_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
EYE_CASCADE_PATH  = cv2.data.haarcascades + "haarcascade_eye.xml"

_mood_check_active = False


def analyze_face_mood(frame):
    """
    Detect tiredness/stress from webcam using:
    - Eye openness (closed/droopy = tired)
    - Blink rate
    - Face presence (looking away = distracted)
    Returns: (mood, confidence, details)
    """
    face_cascade = cv2.CascadeClassifier(FACE_CASCADE_PATH)
    eye_cascade  = cv2.CascadeClassifier(EYE_CASCADE_PATH)

    gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, 1.1, 4, minSize=(80, 80))

    if len(faces) == 0:
        return "away", 0.5, "Not at desk"

    # Analyze first face
    x, y, w, h = faces[0]
    roi_gray   = gray[y:y+h, x:x+w]

    eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 3, minSize=(20, 20))

    eye_count    = len(eyes)
    eye_openness = 0

    for (ex, ey, ew, eh) in eyes:
        # Measure eye openness ratio
        eye_roi = roi_gray[ey:ey+eh, ex:ex+ew]
        # Darker eye region = more closed
        mean_val     = np.mean(eye_roi)
        eye_openness += mean_val

    if eye_count > 0:
        eye_openness /= eye_count

    # Determine mood
    if eye_count == 0:
        return "very_tired", 0.8, "Eyes closed or very droopy"
    elif eye_count == 1:
        return "tired", 0.6, "One eye barely open"
    elif eye_openness < 80:
        return "tired", 0.7, "Eyes appear droopy"
    elif eye_openness < 120:
        return "neutral", 0.5, "Normal alertness"
    else:
        return "alert", 0.8, "Eyes wide open, alert"


def check_user_mood_from_webcam(speak_fn, ask_ai_fn=None):
    """
    Single mood check — capture frame, analyze, report.
    'MJ do I look tired?'
    """
    speak_fn("Let me take a look at you.")
    time.sleep(0.5)

    frame = capture_from_webcam()
    if frame is None:
        return "Camera not available."

    mood, confidence, details = analyze_face_mood(frame)

    # Save photo for reference
    ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(PHOTOS_DIR, f"mood_{ts}.jpg")
    cv2.imwrite(path, frame)

    # Log mood
    log = _load_vision_log()
    log["mood_history"].append({
        "time":       datetime.now().strftime("%Y-%m-%d %H:%M"),
        "mood":       mood,
        "confidence": confidence,
        "details":    details
    })
    log["mood_history"] = log["mood_history"][-50:]
    _save_vision_log(log)

    # Respond based on mood
    responses = {
        "very_tired": "Bro you look really tired yaar. Seriously, go rest. The code will still be there tomorrow.",
        "tired":      "You look a bit tired Ankit. Maybe take a short break? 10 minutes away from screen will help.",
        "neutral":    "You look okay! Normal tiredness for this time of day.",
        "alert":      "You look fresh and focused! Good energy bro, keep going!",
        "away":       "You're not at your desk — or looking away from camera.",
    }

    response = responses.get(mood, "Couldn't determine your mood clearly.")
    speak_fn(response)

    return f"Mood detected: {mood} ({details})"


def start_mood_monitor(speak_fn, interval_minutes=30):
    """
    Background thread — periodically checks if user looks tired.
    Warns if consistently tired.
    """
    global _mood_check_active

    if _mood_check_active:
        return "Mood monitor already running."

    _mood_check_active = True

    def _loop():
        global _mood_check_active
        tired_count = 0

        while _mood_check_active:
            time.sleep(interval_minutes * 60)

            try:
                frame = capture_from_webcam()
                if frame is None:
                    continue

                mood, confidence, _ = analyze_face_mood(frame)

                if mood in ["tired", "very_tired"]:
                    tired_count += 1
                    if tired_count >= 2:
                        speak_fn(
                            "Ankit you've looked tired for a while now. "
                            "Please take a proper break yaar. "
                            "Close the laptop for 15 minutes."
                        )
                        tired_count = 0
                    else:
                        speak_fn("Hey, you're looking a little tired. Take a short break.")
                else:
                    tired_count = 0  # reset if looking okay

                # Log to vision log
                log = _load_vision_log()
                log["mood_history"].append({
                    "time":  datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "mood":  mood,
                    "auto":  True
                })
                _save_vision_log(log)

            except Exception as e:
                print(f"[Mood monitor error]: {e}")

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return f"Mood monitor started. I'll check every {interval_minutes} minutes."


def stop_mood_monitor():
    global _mood_check_active
    _mood_check_active = False
    return "Mood monitor stopped."


def get_mood_history_report():
    """How have I been looking today?"""
    log     = _load_vision_log()
    history = log.get("mood_history", [])
    today   = datetime.now().strftime("%Y-%m-%d")
    today_h = [h for h in history if h.get("time", "").startswith(today)]

    if not today_h:
        return "No mood data for today yet. Say 'MJ do I look tired?' to check."

    moods     = [h["mood"] for h in today_h]
    tired_pct = int((moods.count("tired") + moods.count("very_tired")) / len(moods) * 100)

    return (
        f"Today I checked your mood {len(today_h)} times. "
        f"You looked tired {tired_pct}% of the time. "
        f"Most recent: {today_h[-1]['mood']}."
    )


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_vision_command(command, speak_fn=None, ask_ai_fn=None):
    """Route all vision commands. Returns response or None."""
    c = command.lower().strip()

    # ── Screen watching ───────────────────────────────────────────────────────
    if any(p in c for p in [
        "start screen watch", "watch my screen",
        "monitor my screen", "track my screen time",
        "start watching"
    ]):
        if speak_fn:
            return start_screen_watch(speak_fn)

    elif any(p in c for p in [
        "stop screen watch", "stop watching",
        "stop screen monitor"
    ]):
        return stop_screen_watch()

    elif any(p in c for p in [
        "screen time", "screen usage", "what have i been doing",
        "app usage", "how long on", "time spent"
    ]):
        return get_screen_usage_report(speak_fn)

    # ── Read notes ────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "read my notes", "read notes", "scan my notes",
        "read handwriting", "what does this say",
        "read this paper", "read this page"
    ]):
        if speak_fn:
            return read_handwritten_notes(speak_fn, ask_ai_fn)

    # ── QR code ───────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "scan qr", "read qr", "qr code",
        "scan this code", "scan barcode"
    ]):
        if speak_fn:
            return scan_qr_code(speak_fn)

    # ── Mood/tiredness ────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "do i look tired", "how do i look", "am i tired",
        "check my face", "am i stressed", "look at me",
        "how am i looking", "do i look okay"
    ]):
        if speak_fn:
            return check_user_mood_from_webcam(speak_fn, ask_ai_fn)

    elif any(p in c for p in [
        "start mood monitor", "watch my face",
        "monitor my tiredness", "check me every"
    ]):
        mins = 30
        m = re.search(r"every\s+(\d+)\s+min", c)
        if m:
            mins = int(m.group(1))
        if speak_fn:
            return start_mood_monitor(speak_fn, mins)

    elif any(p in c for p in [
        "stop mood monitor", "stop face watch"
    ]):
        return stop_mood_monitor()

    elif any(p in c for p in [
        "mood history", "how tired was i", "face report"
    ]):
        return get_mood_history_report()

    return None