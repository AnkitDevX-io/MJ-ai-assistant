# security/mj_security.py
# MJ — Full Security Module
# 1. Voice Authentication — only Ankit's voice works
# 2. Sensitive Command Confirmation — "Are you sure?"
# 3. Activity Logs — full history of everything MJ did

import os
import json
import time
import hashlib
import threading
import subprocess
import numpy as np
from datetime import datetime

HOME           = os.path.expanduser("~")
VOICE_PROFILE  = os.path.join(HOME, ".mj_voice_profile.npy")
VOICE_LOCK     = os.path.join(HOME, ".mj_voice_locked")
ACTIVITY_LOG   = os.path.join(HOME, ".mj_activity_log.json")
SECURITY_CFG   = os.path.join(HOME, ".mj_security.json")

# ══════════════════════════════════════════════════════════════════════════════
#  🔐 1. VOICE AUTHENTICATION
# ══════════════════════════════════════════════════════════════════════════════

# Commands that REQUIRE voice auth (high security)
AUTH_REQUIRED_COMMANDS = [
    "shutdown", "restart", "delete", "format",
    "send email", "transfer", "password",
    "remove", "uninstall", "git push",
    "whatsapp", "send message"
]

# How many voice samples to collect during enrollment
ENROLLMENT_SAMPLES = 5
MATCH_THRESHOLD    = 0.82  # 82% similarity required — adjust if needed


# Use same mic device as main.py
MIC_DEVICE_INDEX = 9

def _record_audio_sample(duration=3, sample_rate=16000):
    """
    Record audio using speech_recognition library —
    same lib as main.py so no mic conflict.
    Returns numpy array of audio data.
    """
    import speech_recognition as sr
    import io, wave, struct

    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 200  # low threshold — capture all audio

    try:
        with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.3)
            print(f"[Voice Auth]: Recording {duration}s sample...")
            audio = recognizer.record(source, duration=duration)

        # Convert AudioData to numpy array
        raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
        samples = struct.unpack(f"{len(raw)//2}h", raw)
        arr = np.array(samples, dtype=np.float32) / 32768.0
        return arr

    except Exception as e:
        print(f"[Voice Auth]: Recording error: {e}")
        return None


def _extract_voice_features(audio):
    """
    Extract MFCC-like features from audio for voice fingerprinting.
    Uses librosa if available, falls back to simple FFT features.
    """
    if audio is None or len(audio) == 0:
        return None
    try:
        import librosa
        mfcc = librosa.feature.mfcc(y=audio, sr=16000, n_mfcc=20)
        return np.mean(mfcc, axis=1)  # 20-dim voice fingerprint
    except ImportError:
        # Fallback: simple FFT-based features (less accurate but works)
        fft    = np.abs(np.fft.rfft(audio))
        # Divide into 20 frequency bands
        bands  = np.array_split(fft, 20)
        return np.array([np.mean(b) for b in bands])


def _cosine_similarity(a, b):
    """Cosine similarity between two feature vectors."""
    if a is None or b is None:
        return 0.0
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def enroll_voice(speak_fn):
    """
    Enroll Ankit's voice — collects 5 samples and saves average profile.
    Say: 'MJ enroll my voice'
    """
    global ENROLLMENT_ACTIVE
    ENROLLMENT_ACTIVE = True  # pause main listening loop

    speak_fn("Starting voice enrollment. I'll record your voice 5 times.")
    speak_fn("This will make sure only YOU can control me.")
    speak_fn("Please stay quiet between samples — only speak when I ask.")
    time.sleep(1.5)

    features_list = []
    i = 0
    while i < ENROLLMENT_SAMPLES:
        speak_fn(f"Sample {i+1} of {ENROLLMENT_SAMPLES}. Say: Hey MJ, this is Ankit.")
        time.sleep(0.8)

        speak_fn(f"Sample {i+1} of {ENROLLMENT_SAMPLES}. Say: Hey MJ, this is Ankit.")
        time.sleep(1.2)  # give user time to get ready

        audio = _record_audio_sample(duration=3)
        if audio is None:
            speak_fn("Mic error. Trying again.")
            time.sleep(1)
            continue  # retry same sample

        features = _extract_voice_features(audio)
        if features is not None and np.max(np.abs(audio)) > 0.01:
            # Only accept if audio is loud enough (not silence)
            features_list.append(features)
            speak_fn("Got it!")
            i += 1  # only advance on success
        else:
            speak_fn("Too quiet, speak louder. Trying again.")

        time.sleep(0.8)

    ENROLLMENT_ACTIVE = False  # resume main loop

    if len(features_list) < 3:
        speak_fn("Not enough samples. Enrollment failed. Try again.")
        return False

    # Save average voice profile
    avg_profile = np.mean(features_list, axis=0)
    np.save(VOICE_PROFILE, avg_profile)

    # Save security config
    cfg = load_security_config()
    cfg["voice_auth_enabled"] = True
    cfg["enrolled_date"]      = datetime.now().isoformat()
    cfg["enrollment_samples"] = len(features_list)
    save_security_config(cfg)

    speak_fn("Voice enrollment complete! Only your voice can control me now.")
    log_activity("SECURITY", "Voice enrollment completed")
    return True


def verify_voice(speak_fn=None):
    """
    Verify current speaker is Ankit.
    Returns True if verified, False if stranger detected.
    """
    if not os.path.exists(VOICE_PROFILE):
        # No profile enrolled — allow access (open mode)
        return True

    cfg = load_security_config()
    if not cfg.get("voice_auth_enabled", False):
        return True

    audio    = _record_audio_sample(duration=2)
    features = _extract_voice_features(audio)

    if features is None:
        return True  # Can't verify, allow with warning

    saved_profile = np.load(VOICE_PROFILE)
    similarity    = _cosine_similarity(features, saved_profile)

    print(f"[Voice Auth]: Similarity score: {similarity:.3f} (threshold: {MATCH_THRESHOLD})")

    if similarity >= MATCH_THRESHOLD:
        return True
    else:
        if speak_fn:
            speak_fn("Voice not recognized. Access denied.")
        log_activity("SECURITY", f"Unauthorized access attempt. Similarity: {similarity:.3f}")
        return False


def is_auth_required(command):
    """Check if a command requires voice authentication."""
    c = command.lower()
    return any(w in c for w in AUTH_REQUIRED_COMMANDS)


def check_voice_auth(command, speak_fn):
    """
    Full auth check — only runs verification for sensitive commands.
    Returns True if command can proceed.
    """
    cfg = load_security_config()
    if not cfg.get("voice_auth_enabled", False):
        return True  # Auth not set up — open mode

    if not is_auth_required(command):
        return True  # Low-risk command — no auth needed

    if not os.path.exists(VOICE_PROFILE):
        return True  # Not enrolled — open mode

    speak_fn("Verifying your voice for this command.")
    return verify_voice(speak_fn)


# ══════════════════════════════════════════════════════════════════════════════
#  ⚠️  2. SENSITIVE COMMAND CONFIRMATION
# ══════════════════════════════════════════════════════════════════════════════

# Commands that need explicit confirmation before running
CONFIRM_REQUIRED = {
    # Pattern: (keywords, warning message)
    "delete":      "This will permanently delete the file. Are you sure?",
    "shutdown":    "This will turn off your laptop. Are you sure?",
    "restart":     "This will restart your laptop. Are you sure?",
    "format":      "WARNING — this will format the drive. Are you absolutely sure?",
    "remove":      "This will remove the file or folder. Are you sure?",
    "uninstall":   "This will uninstall the application. Are you sure?",
    "git push":    "This will push code to GitHub. Are you sure?",
    "kill":        "This will force-close the process. Are you sure?",
    "pkill":       "This will kill the process. Are you sure?",
    "rm -rf":      "DANGER — this is irreversible. Are you absolutely sure?",
    "empty trash": "This will permanently delete trash contents. Are you sure?",
}

_pending_confirmation = {
    "command":  None,
    "callback": None,
    "expires":  0,
}


def needs_confirmation(command):
    """Check if command needs user confirmation. Returns warning or None."""
    c = command.lower()
    for keyword, warning in CONFIRM_REQUIRED.items():
        if keyword in c:
            return warning
    return None


def request_confirmation(command, speak_fn, execute_fn):
    """
    Ask user to confirm a sensitive command.
    Stores the pending action for 15 seconds.
    """
    global _pending_confirmation

    warning = needs_confirmation(command)
    if not warning:
        return False  # No confirmation needed

    speak_fn(warning)
    speak_fn("Say 'yes do it' or 'confirm' to proceed, or 'cancel' to stop.")

    _pending_confirmation["command"]  = command
    _pending_confirmation["callback"] = execute_fn
    _pending_confirmation["expires"]  = time.time() + 15  # 15 second window

    log_activity("CONFIRM_REQUESTED", command)
    return True


def handle_confirmation_response(response, speak_fn):
    """
    Handle yes/no response to a pending confirmation.
    Returns True if confirmation handled, False if no pending action.
    """
    global _pending_confirmation

    if not _pending_confirmation["command"]:
        return False

    # Check if confirmation expired
    if time.time() > _pending_confirmation["expires"]:
        _pending_confirmation = {"command": None, "callback": None, "expires": 0}
        speak_fn("Confirmation timed out. Command cancelled.")
        return True

    r = response.lower()

    # Positive confirmation
    YES_WORDS = ["yes", "confirm", "do it", "yes do it", "haan", "pakka", "sure", "proceed", "go ahead"]
    NO_WORDS  = ["no", "cancel", "stop", "nahi", "don't", "abort", "nevermind", "never mind"]

    if any(w in r for w in YES_WORDS):
        speak_fn("Confirmed. Executing now.")
        cmd = _pending_confirmation["command"]
        cb  = _pending_confirmation["callback"]
        _pending_confirmation = {"command": None, "callback": None, "expires": 0}
        log_activity("CONFIRMED", cmd)
        if cb:
            cb()
        return True

    elif any(w in r for w in NO_WORDS):
        cmd = _pending_confirmation["command"]
        _pending_confirmation = {"command": None, "callback": None, "expires": 0}
        speak_fn("Cancelled. Nothing was changed.")
        log_activity("CANCELLED", cmd)
        return True

    return False


def has_pending_confirmation():
    """Check if there's a pending confirmation waiting."""
    return (
        _pending_confirmation["command"] is not None and
        time.time() < _pending_confirmation["expires"]
    )


# ══════════════════════════════════════════════════════════════════════════════
#  📋 3. ACTIVITY LOGS — full history of everything MJ did
# ══════════════════════════════════════════════════════════════════════════════

def load_activity_log():
    """Load full activity log."""
    if os.path.exists(ACTIVITY_LOG):
        try:
            with open(ACTIVITY_LOG) as f:
                return json.load(f)
        except:
            pass
    return {"entries": []}


def save_activity_log(log):
    with open(ACTIVITY_LOG, "w") as f:
        json.dump(log, f, indent=2)


def log_activity(action_type, detail, result=None):
    """
    Log every action MJ takes.
    action_type: COMMAND, SYSTEM, SECURITY, CONFIRM_REQUESTED, etc.
    """
    log = load_activity_log()

    entry = {
        "time":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type":   action_type,
        "detail": detail,
        "result": result or "",
    }
    log["entries"].append(entry)

    # Keep last 500 entries
    log["entries"] = log["entries"][-500:]
    save_activity_log(log)


def get_activity_summary(count=10):
    """Get last N activity entries as readable text."""
    log  = load_activity_log()
    entries = log.get("entries", [])[-count:]

    if not entries:
        return "No activity logged yet."

    lines = []
    for e in reversed(entries):
        t      = e.get("time", "")
        atype  = e.get("type", "")
        detail = e.get("detail", "")
        result = e.get("result", "")
        line   = f"[{t}] {atype}: {detail}"
        if result:
            line += f" → {result}"
        lines.append(line)

    return "\n".join(lines)


def get_activity_report(speak_fn=None):
    """
    Generate a spoken activity report for today.
    'MJ what did you do today?'
    """
    log     = load_activity_log()
    entries = log.get("entries", [])
    today   = datetime.now().strftime("%Y-%m-%d")

    today_entries = [e for e in entries if e.get("time", "").startswith(today)]

    if not today_entries:
        msg = "I haven't done anything yet today. Give me something to do!"
        if speak_fn:
            speak_fn(msg)
        return msg

    # Count by type
    commands = [e for e in today_entries if e["type"] == "COMMAND"]
    security = [e for e in today_entries if e["type"] == "SECURITY"]
    denied   = [e for e in today_entries if "Unauthorized" in e.get("detail", "")]

    msg_parts = [f"Today I handled {len(today_entries)} actions."]

    if commands:
        msg_parts.append(f"I ran {len(commands)} commands for you.")

    # Most recent 3 commands
    if commands:
        recent = [c["detail"][:40] for c in commands[-3:]]
        msg_parts.append(f"Recent: {', '.join(recent)}.")

    if denied:
        msg_parts.append(f"Warning: {len(denied)} unauthorized access attempt(s) were blocked.")

    report = " ".join(msg_parts)
    if speak_fn:
        speak_fn(report)
    return report


def clear_activity_log(speak_fn=None):
    """Clear the activity log."""
    save_activity_log({"entries": []})
    msg = "Activity log cleared."
    if speak_fn:
        speak_fn(msg)
    return msg


def export_activity_log():
    """Export activity log to a readable text file on Desktop."""
    log     = load_activity_log()
    entries = log.get("entries", [])
    path    = os.path.join(HOME, "Desktop", "mj_activity_log.txt")

    with open(path, "w") as f:
        f.write("MJ Activity Log\n")
        f.write("=" * 50 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total entries: {len(entries)}\n\n")

        for e in entries:
            f.write(f"[{e.get('time','')}] {e.get('type','')}: {e.get('detail','')}")
            if e.get("result"):
                f.write(f" → {e['result']}")
            f.write("\n")

    return f"Activity log exported to Desktop as mj_activity_log.txt — {len(entries)} entries."


# ══════════════════════════════════════════════════════════════════════════════
#  SECURITY CONFIG
# ══════════════════════════════════════════════════════════════════════════════

def load_security_config():
    if os.path.exists(SECURITY_CFG):
        try:
            with open(SECURITY_CFG) as f:
                return json.load(f)
        except:
            pass
    return {
        "voice_auth_enabled":    False,
        "confirm_sensitive":     True,
        "log_all_commands":      True,
        "enrolled_date":         None,
    }


def save_security_config(cfg):
    with open(SECURITY_CFG, "w") as f:
        json.dump(cfg, f, indent=2)


def get_security_status():
    cfg = load_security_config()
    log = load_activity_log()

    voice  = "✅ Enabled" if cfg.get("voice_auth_enabled") else "❌ Not enrolled"
    logs   = len(log.get("entries", []))
    date   = cfg.get("enrolled_date", "Never")[:10] if cfg.get("enrolled_date") else "Never"

    return (
        f"Security status: "
        f"Voice auth: {voice}. "
        f"Sensitive confirmation: {'On' if cfg.get('confirm_sensitive') else 'Off'}. "
        f"Activity log: {logs} entries. "
        f"Voice enrolled on: {date}."
    )


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_security_command(command, speak_fn=None, ask_ai_fn=None):
    """Route security commands. Returns response or None."""
    c = command.lower().strip()

    # ── Voice enrollment ──────────────────────────────────────────────────────
    if any(p in c for p in [
        "enroll my voice", "register my voice",
        "train my voice", "setup voice auth",
        "voice enrollment", "set up voice"
    ]):
        if speak_fn:
            threading.Thread(
                target=enroll_voice, args=(speak_fn,), daemon=True
            ).start()
            return "Starting voice enrollment!"

    # ── Security status ───────────────────────────────────────────────────────
    elif any(p in c for p in [
        "security status", "security settings",
        "is voice auth on", "voice auth status"
    ]):
        return get_security_status()

    # ── Activity log / what did you do ───────────────────────────────────────
    elif any(p in c for p in [
        "what did you do", "activity log", "show history",
        "what have you done", "mj history", "show log",
        "what did you do today", "your history"
    ]):
        return get_activity_report(speak_fn)

    elif any(p in c for p in [
        "export log", "save activity log", "download log",
        "export activity"
    ]):
        return export_activity_log()

    elif any(p in c for p in [
        "clear log", "clear activity", "delete log",
        "wipe log", "reset log"
    ]):
        return clear_activity_log(speak_fn)

    # ── Disable/enable voice auth ─────────────────────────────────────────────
    elif any(p in c for p in ["disable voice auth", "turn off voice auth"]):
        cfg = load_security_config()
        cfg["voice_auth_enabled"] = False
        save_security_config(cfg)
        return "Voice authentication disabled. Anyone can control me now."

    elif any(p in c for p in ["enable voice auth", "turn on voice auth"]):
        if os.path.exists(VOICE_PROFILE):
            cfg = load_security_config()
            cfg["voice_auth_enabled"] = True
            save_security_config(cfg)
            return "Voice authentication enabled."
        return "No voice profile found. Say 'enroll my voice' first."

    return None