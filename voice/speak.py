# voice/speak.py
# MJ — Natural Voice System with Interrupt Support
# Alexa/Siri technique — mic is blocked while speaking

import subprocess
import os
import re
import time
import threading
import tempfile

HOME        = os.path.expanduser("~")
PIPER_MODEL = os.path.join(HOME, ".local", "share", "piper", "en_US-amy-medium.onnx")

# ── Speech Queue — only ONE thing speaks at a time ────────────────────────────
import queue
_speech_queue    = queue.Queue()
_queue_running   = False
_queue_lock      = threading.Lock()
_last_speak_time = 0
MIN_SPEAK_GAP    = 10  # increased from 8

PRIMARY_VOICE  = "en-IN-NeerjaExpressiveNeural"
FALLBACK_VOICE = "en-IN-NeerjaNeural"
VOICE_RATE     = "+10%"
VOICE_PITCH    = "+0Hz"

# ── Global playback control ───────────────────────────────────────────────────
_current_process  = None
_speaking         = False
_interrupt_flag   = False
_process_lock     = threading.Lock()
_speech_ended_at  = 0.0
_speech_started_at = 0.0  # ← NEW: track when MJ started speaking

# ── KEY FIX: increased from 1.5 to 3.0 ───────────────────────────────────────
SPEAKER_COOLDOWN  = 4.0   # seconds mic stays blocked after MJ finishes


def is_speaking():
    return _speaking


def get_speech_ended_at():
    return _speech_ended_at


def stop_speaking():
    """Stop MJ mid-sentence — called when Ankit starts talking."""
    global _current_process, _speaking, _interrupt_flag
    _interrupt_flag = True
    with _process_lock:
        if _current_process:
            try:
                _current_process.terminate()
                _current_process.kill()
            except Exception:
                pass
            _current_process = None
    _speaking = False


def _play_audio(filepath):
    """Play audio file — blocks until done or interrupted."""
    global _current_process, _speaking, _interrupt_flag, \
           _speech_ended_at, _speech_started_at

    if not os.path.exists(filepath):
        return

    _interrupt_flag    = False
    _speaking          = True
    _speech_started_at = time.time()

    with _process_lock:
        _current_process = subprocess.Popen(
            ["mpv", "--no-terminal", "--really-quiet", "--volume=100", filepath],
        )

    while True:
        if _current_process is None:
            break
        ret = _current_process.poll()
        if ret is not None:
            break
        if _interrupt_flag:
            try:
                _current_process.terminate()
            except Exception:
                pass
            break
        time.sleep(0.05)

    with _process_lock:
        _current_process = None

    _speaking        = False
    _speech_ended_at = time.time()  # ← exact time MJ stopped speaking

    try:
        os.remove(filepath)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  TEXT PREPROCESSING
# ══════════════════════════════════════════════════════════════════════════════

def preprocess_for_tts(text):
    if not text:
        return ""
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002600-\U000027BF"
        "\U0001F900-\U0001F9FF"
        "]+",
        flags=re.UNICODE
    )
    text = emoji_pattern.sub('', text)
    text = ' '.join(text.split())
    words = text.split()
    if len(words) > 150:
        text = ' '.join(words[:150]) + '.'
    return text.strip()


# ══════════════════════════════════════════════════════════════════════════════
#  TTS ENGINES
# ══════════════════════════════════════════════════════════════════════════════

def speak_gtts(text):
    try:
        from gtts import gTTS
        ts       = int(time.time() * 1000)
        out_path = f"/tmp/mj_gtts_{ts}.mp3"
        tts      = gTTS(text=text, lang="en", tld="co.in", slow=False)
        tts.save(out_path)
        if os.path.exists(out_path):
            _play_audio(out_path)
            return True
    except Exception as e:
        print(f"[gTTS error]: {e}")
    return False


def speak_edge_tts(text, voice=PRIMARY_VOICE):
    try:
        import asyncio
        import edge_tts

        async def _generate():
            ts          = int(time.time() * 1000)
            out_path    = f"/tmp/mj_edge_{ts}.mp3"
            communicate = edge_tts.Communicate(
                text=text, voice=voice,
                rate=VOICE_RATE, pitch=VOICE_PITCH
            )
            await communicate.save(out_path)
            return out_path

        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            out_path = loop.run_until_complete(_generate())
        except RuntimeError:
            loop     = asyncio.new_event_loop()
            out_path = loop.run_until_complete(_generate())
            loop.close()

        if os.path.exists(out_path):
            _play_audio(out_path)
            return True
    except Exception as e:
        print(f"[edge-tts error]: {e}")
    return False


def speak_piper(text):
    try:
        piper_bin = None
        for path in ["piper",
                     os.path.join(HOME, ".local", "bin", "piper"),
                     "/usr/local/bin/piper"]:
            try:
                subprocess.run([path, "--version"], capture_output=True, timeout=2)
                piper_bin = path
                break
            except Exception:
                continue

        if not piper_bin or not os.path.exists(PIPER_MODEL):
            return False

        ts  = int(time.time() * 1000)
        tmp = f"/tmp/mj_piper_{ts}.wav"
        subprocess.run(
            [piper_bin, "--model", PIPER_MODEL, "--output_file", tmp],
            input=text.encode(), capture_output=True, timeout=15
        )
        if os.path.exists(tmp):
            _play_audio(tmp)
            return True
    except Exception as e:
        print(f"[Piper error]: {e}")
    return False


def speak_espeak(text):
    try:
        subprocess.run(
            ["espeak", "-v", "en-us+f4", "-s", "145", "-p", "55", "-a", "180", text],
            timeout=30
        )
        return True
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════════════════════
#  ENGINE DETECTION
# ══════════════════════════════════════════════════════════════════════════════

_working_engine = None
_engine_checked = False


def detect_working_engine():
    global _working_engine, _engine_checked
    if _engine_checked:
        return _working_engine

    try:
        from gtts import gTTS
        import urllib.request
        urllib.request.urlopen("https://translate.google.com", timeout=5)
        _working_engine = "gtts"
        _engine_checked = True
        print("[Voice]: Using gTTS — Indian English voice ✅")
        return _working_engine
    except Exception:
        pass

    try:
        import edge_tts, asyncio as _aio, urllib.request
        urllib.request.urlopen("https://www.bing.com", timeout=5)
        async def _test():
            c = edge_tts.Communicate("hello", voice=PRIMARY_VOICE)
            async for chunk in c.stream():
                if chunk["type"] == "audio":
                    return True
            return False
        loop = _aio.new_event_loop()
        ok   = loop.run_until_complete(_test())
        loop.close()
        if ok:
            _working_engine = "edge_tts"
            _engine_checked = True
            print("[Voice]: Using NeerjaExpressiveNeural ✅")
            return _working_engine
    except Exception:
        pass

    if os.path.exists(PIPER_MODEL):
        _working_engine = "piper"
        _engine_checked = True
        print("[Voice]: Using Piper TTS ✅")
        return _working_engine

    _working_engine = "espeak"
    _engine_checked = True
    print("[Voice]: Using espeak (fallback)")
    return _working_engine


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN SPEAK FUNCTION
# ══════════════════════════════════════════════════════════════════════════════

def _do_speak(text):
    global _last_speak_time
    if not text or not text.strip():
        return
    print(f"MJ: {text}")
    clean = preprocess_for_tts(text)
    if not clean:
        return
    engine = detect_working_engine()
    if engine == "gtts":
        if not speak_gtts(clean):
            speak_espeak(clean)
    elif engine == "edge_tts":
        if not speak_edge_tts(clean):
            speak_gtts(clean) or speak_espeak(clean)
    elif engine == "piper":
        if not speak_piper(clean):
            speak_espeak(clean)
    else:
        speak_espeak(clean)
    _last_speak_time = time.time()
    time.sleep(0.3)


def _queue_worker():
    global _queue_running
    while _queue_running:
        try:
            text, priority = _speech_queue.get(timeout=1)
            _do_speak(text)
            _speech_queue.task_done()
        except queue.Empty:
            continue
        except Exception as e:
            print(f"[Speech queue error]: {e}")


def start_speech_queue():
    global _queue_running
    if _queue_running:
        return
    _queue_running = True
    t = threading.Thread(target=_queue_worker, daemon=True)
    t.start()


_last_spoken_text = ""


def speak(text, priority=1):
    global _last_speak_time, _last_spoken_text

    if not text or not text.strip():
        return

    if text.strip() == _last_spoken_text.strip() and priority > 0:
        print(f"[Speak]: Skipping duplicate: {text[:40]}")
        return
    _last_spoken_text = text

    if not _queue_running:
        start_speech_queue()

    if priority == 2:
        if time.time() - _last_speak_time < MIN_SPEAK_GAP:
            return
        if _speech_queue.qsize() > 0:
            return

    if priority == 0:
        with _queue_lock:
            while not _speech_queue.empty():
                try:
                    _speech_queue.get_nowait()
                except:
                    break
        _do_speak(text)
        return

    _speech_queue.put((text, priority))


def speak_bg(text):
    def _bg():
        speak(text, priority=2)
    threading.Thread(target=_bg, daemon=True).start()


def speak_now(text):
    speak(text, priority=0)