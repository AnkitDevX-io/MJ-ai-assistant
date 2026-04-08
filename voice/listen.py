# voice/listen.py
# MJ — Listen Module
# Alexa/Siri technique — mic blocked while MJ is speaking
# FIXED: removed _stop_mj_if_speaking() from listen() — was causing self-interrupt

import re
import time
import threading
import speech_recognition as sr

MIC_DEVICE_INDEX      = 9
LANGUAGE_PRIMARY      = "en-IN"
LANGUAGE_HINDI        = "hi-IN"
ENERGY_THRESHOLD      = 300
DYNAMIC_ENERGY        = True
PAUSE_THRESHOLD       = 1.0
PHRASE_THRESHOLD      = 0.3
NON_SPEAKING_DURATION = 0.6
AMBIENT_DURATION      = 0.3

HINGLISH_CORRECTIONS = {
    "amj": "hey mj", "kmj": "hey mj", "emj": "hey mj",
    "hmj": "hey mj", "ok mj": "hey mj", "okay mj": "hey mj",
    "band kar": "close", "khol": "open", "baja": "play",
    "rok": "stop", "bhej": "send", "bana": "create",
    "dikhao": "show", "batao": "tell me", "dhundo": "search",
    "haan": "yes", "nahi": "no", "kya haal": "how are you",
    "theek hai": "okay", "shukriya": "thank you",
    "whatsup": "what's up", "whatapp": "whatsapp",
    "what sap": "whatsapp", "you tube": "youtube",
}

PEOPLE_NAME_CORRECTIONS = {
    "prachi": "Prachi", "prachee": "Prachi", "praachi": "Prachi",
    "parachi": "Prachi", "praci": "Prachi",
    "dhanashri": "Dhanashri", "dhanashree": "Dhanashri",
    "dhanasri": "Dhanashri", "dhonashri": "Dhanashri",
    "dhanshri": "Dhanashri", "dhanusri": "Dhanashri",
    "danashri": "Dhanashri",
    "gauri": "Gauri", "gowri": "Gauri", "gouri": "Gauri",
    "gauree": "Gauri", "gawri": "Gauri", "gori": "Gauri",
    "gore": "Gauri",
    "amishaa": "Amishaa", "amisha": "Amishaa", "amesha": "Amishaa",
    "ameesha": "Amishaa", "amisa": "Amishaa",
    "siya": "Siya", "sia": "Siya", "seya": "Siya", "siyaa": "Siya",
    "rajesh": "Rajesh", "rajish": "Rajesh", "rajeesh": "Rajesh",
    "aarti": "Aarti", "arti": "Aarti", "arthi": "Aarti",
    "ankit": "Ankit", "ankeet": "Ankit", "anket": "Ankit",
}


def _sounds_like(word, target):
    w = word.lower().strip()
    t = target.lower().strip()
    if w == t:
        return True
    for suffix in ["'s", "s", "ee", "i", "a"]:
        if w.endswith(suffix) and t == w[:-len(suffix)]:
            return True
        if t.endswith(suffix) and w == t[:-len(suffix)]:
            return True
    if len(w) > 3 and len(t) > 3:
        match = sum(1 for a, b in zip(w, t) if a == b)
        if match / max(len(w), len(t)) >= 0.75:
            return True
    return False


def correct_name(word):
    if word.lower() in PEOPLE_NAME_CORRECTIONS:
        return PEOPLE_NAME_CORRECTIONS[word.lower()]
    all_names = set(PEOPLE_NAME_CORRECTIONS.values())
    for name in all_names:
        if _sounds_like(word, name):
            return name
    return word


def apply_corrections(text):
    result = text.lower().strip()
    for wrong, correct in HINGLISH_CORRECTIONS.items():
        if wrong in result:
            result = result.replace(wrong, correct)
    words       = result.split()
    fixed_words = []
    for w in words:
        clean     = re.sub(r"[^a-zA-Z']", "", w)
        corrected = correct_name(clean)
        if corrected != clean:
            fixed_words.append(corrected)
            print(f"[Name fix]: '{clean}' → '{corrected}'")
        else:
            fixed_words.append(w)
    return " ".join(fixed_words)


# ══════════════════════════════════════════════════════════════════════════════
#  ALEXA/SIRI TECHNIQUE — Block mic while MJ is speaking
# ══════════════════════════════════════════════════════════════════════════════

def _wait_for_mj_to_finish():
    """
    Block mic until MJ fully finishes speaking + cooldown drains.
    This is exactly how Alexa/Siri prevent self-capture.

    Step 1: Wait for MJ to stop speaking
    Step 2: Wait extra SPEAKER_COOLDOWN seconds for echo to die out
    Step 3: Only then open mic — safe to listen
    """
    try:
        from voice.speak import is_speaking, _speech_ended_at, SPEAKER_COOLDOWN

        # Step 1 — Wait for MJ to finish speaking (max 30 sec safety limit)
        wait_start = time.time()
        while is_speaking():
            time.sleep(0.05)
            if time.time() - wait_start > 30:
                break

        # Step 2 — Wait for echo/reverb to fully die out
        time_since_stopped = time.time() - _speech_ended_at
        if time_since_stopped < SPEAKER_COOLDOWN:
            remaining = SPEAKER_COOLDOWN - time_since_stopped
            time.sleep(remaining)

    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN LISTEN FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

def listen(timeout=10, phrase_limit=20):
    """
    Listen for full sentences.
    Mic is blocked while MJ is speaking — Alexa/Siri technique.
    _stop_mj_if_speaking() removed — was causing MJ to interrupt herself.
    """

    # ── Block mic until MJ finishes + echo fully clears ───────────────────
    _wait_for_mj_to_finish()

    recognizer = sr.Recognizer()
    recognizer.energy_threshold         = ENERGY_THRESHOLD
    recognizer.dynamic_energy_threshold = DYNAMIC_ENERGY
    recognizer.pause_threshold          = PAUSE_THRESHOLD
    recognizer.phrase_threshold         = PHRASE_THRESHOLD
    recognizer.non_speaking_duration    = NON_SPEAKING_DURATION

    try:
        with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
            print("🎤 Listening...")
            recognizer.adjust_for_ambient_noise(source, duration=AMBIENT_DURATION)
            try:
                audio = recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_limit
                )
                # NOTE: _stop_mj_if_speaking() intentionally removed here
                # It was causing MJ to capture her own voice and self-interrupt
            except sr.WaitTimeoutError:
                return ""
    except OSError as e:
        if "9985" in str(e) or "9997" in str(e):
            time.sleep(0.5)
            return ""
        print(f"[Mic error]: {e}")
        return ""
    except Exception as e:
        print(f"[Mic error]: {e}")
        return ""

    try:
        text = recognizer.recognize_google(audio, language=LANGUAGE_PRIMARY)
        if text:
            corrected = apply_corrections(text)
            print(f"You said: {corrected}")
            return corrected
    except sr.UnknownValueError:
        try:
            text = recognizer.recognize_google(audio, language=LANGUAGE_HINDI)
            if text:
                corrected = apply_corrections(text)
                print(f"You said (Hindi): {corrected}")
                return corrected
        except Exception:
            return ""
    except sr.RequestError as e:
        print(f"[Speech API error]: {e}")
        return _try_offline(audio, recognizer)
    except Exception:
        return ""
    return ""


def _try_offline(audio, recognizer):
    try:
        text = recognizer.recognize_sphinx(audio)
        if text:
            return apply_corrections(text)
    except Exception:
        pass
    return ""


# ── Voice Activity Detector ───────────────────────────────────────────────────

_vad_active  = False
_last_energy = 0


def start_voice_activity_detector():
    global _vad_active
    if _vad_active:
        return
    _vad_active = True

    def _vad_loop():
        global _vad_active
        while _vad_active:
            try:
                from voice.speak import is_speaking, stop_speaking
                if not is_speaking():
                    time.sleep(0.1)
                    continue
                time.sleep(0.3)
            except Exception:
                time.sleep(0.2)

    t = threading.Thread(target=_vad_loop, daemon=True)
    t.start()
    print("🎤 Voice Activity Detector started")


def stop_voice_activity_detector():
    global _vad_active
    _vad_active = False


def listen_for_wake_word(wake_words=None, timeout=3):
    """Fast wake word detection — also blocks mic while MJ is speaking."""
    if wake_words is None:
        wake_words = [
            "hey mj", "ok mj", "okay mj", "mj",
            "hey mg", "amj", "kmj", "hmj", "emj",
            "aye mj", "hi mj"
        ]

    # Block if MJ is speaking
    _wait_for_mj_to_finish()

    recognizer = sr.Recognizer()
    recognizer.energy_threshold         = ENERGY_THRESHOLD
    recognizer.dynamic_energy_threshold = DYNAMIC_ENERGY
    recognizer.pause_threshold          = 0.5
    recognizer.non_speaking_duration    = 0.3

    try:
        with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.2)
            try:
                audio = recognizer.listen(
                    source, timeout=timeout, phrase_time_limit=4
                )
            except sr.WaitTimeoutError:
                return False, ""
    except Exception:
        return False, ""

    try:
        text      = recognizer.recognize_google(audio, language=LANGUAGE_PRIMARY).lower()
        corrected = apply_corrections(text)
        print(f"[Wake check]: {corrected}")
        for ww in wake_words:
            if ww in corrected:
                return True, corrected
        if "mj" in corrected.replace(" ", ""):
            return True, corrected
        return False, corrected
    except Exception:
        return False, ""


def calibrate_mic(speak_fn=None):
    recognizer = sr.Recognizer()
    if speak_fn:
        speak_fn("Calibrating microphone. Please stay quiet for 3 seconds.")
    try:
        with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
            recognizer.adjust_for_ambient_noise(source, duration=3)
            new_threshold = recognizer.energy_threshold
        global ENERGY_THRESHOLD
        ENERGY_THRESHOLD = new_threshold
        msg = f"Microphone calibrated! Sensitivity set to {new_threshold:.0f}."
        if speak_fn:
            speak_fn(msg)
        return msg
    except Exception as e:
        return f"Calibration failed: {e}"


def test_microphone(speak_fn=None):
    if speak_fn:
        speak_fn("Testing microphone. Say something.")
    result = listen(timeout=5, phrase_limit=5)
    msg = f"Microphone working! I heard: {result}" if result else "Microphone test failed."
    if speak_fn:
        speak_fn(msg)
    return msg


def smart_listen(timeout=10, phrase_limit=20):
    """Smart listen with keyboard fallback."""
    from brain.mj_self_heal import _keyboard_mode
    if _keyboard_mode:
        from brain.mj_self_heal import get_keyboard_input
        return get_keyboard_input()
    return listen(timeout=timeout, phrase_limit=phrase_limit)