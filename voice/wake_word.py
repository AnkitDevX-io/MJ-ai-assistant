# voice/wake_word.py

import speech_recognition as sr

# ── All wake words in LOWERCASE — because text is .lower()'d before matching ──
WAKE_WORDS = [
    "hey mj",
    "ok mj",
    "okay mj",
    "mj",
    "hey mj please",
    "wake up mj",
    "mj wake up",
    "hi mj",
    # Fallbacks for common misheard versions
    "hey mg",
    "ok mg",
    "hey emjay",
    "em jay",
]


def wait_for_wake_word():
    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 300
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.6

    print("🟢 Waiting for wake word... (say 'Hey MJ')")

    while True:
        try:
            with sr.Microphone(device_index=9) as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(
                    source,
                    timeout=5,
                    phrase_time_limit=4
                )

            # ── Try Google first (online), fall back to Sphinx (offline) ──────
            text = None

            try:
                text = recognizer.recognize_google(
                    audio,
                    language="en-IN"
                ).lower().strip()
            except sr.RequestError:
                # No internet — try offline recognition
                try:
                    text = recognizer.recognize_sphinx(audio).lower().strip()
                    print(f"[Wake check offline]: {text}")
                except Exception:
                    continue
            except sr.UnknownValueError:
                continue

            if text:
                print(f"[Wake check]: {text}")

                # ── Exact match ───────────────────────────────────────────────
                if any(wake in text for wake in WAKE_WORDS):
                    print("🔥 Wake word detected!")
                    return

                # ── Fuzzy fallback — catches "mj" anywhere in the phrase ─────
                # e.g. "hmj", "umj", "nmj" from mic noise
                if "mj" in text.replace(" ", ""):
                    print("🔥 Wake word detected (fuzzy match)!")
                    return

        except sr.WaitTimeoutError:
            continue

        except sr.UnknownValueError:
            continue

        except sr.RequestError as e:
            print(f"[Wake word network error]: {e}")
            continue

        except Exception:
            continue
