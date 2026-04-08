# main.py

# ── Suppress ALSA/JACK spam — must be very first import ───────────────────────
from utils.alsa_suppress import suppress_alsa
suppress_alsa()

# ── Standard imports ──────────────────────────────────────────────────────────
import sys
import os
import time
import threading

# ── Project imports ───────────────────────────────────────────────────────────
from config import ASSISTANT_NAME, USER_NAME
from brain.ai_brain import ask_ai, clear_history, get_morning_checkin
from voice.listen import listen, calibrate_mic, test_microphone, listen_for_wake_word, start_voice_activity_detector
from voice.speak import speak, speak_bg, speak_now, start_speech_queue
from voice.wake_word import wait_for_wake_word
from commands.system_tasks import execute_command
from commands.mj_powers import start_system_monitor
from commands.mj_agent import (
    handle_agent_command, start_reminder_monitor,
    get_session_greeting, check_for_follow_up_worthy
)
from commands.mj_whatsapp_reader import handle_whatsapp_reader_command
from vision.mj_vision import handle_vision_command, start_screen_watch
from vision.mj_deep_vision import handle_deep_vision_command
from brain.mj_long_memory import (
    handle_memory_command, start_memory_background,
    check_dots, get_conversation_stats
)
from brain.mj_predictive import (
    handle_predictive_command, start_predictor,
    record_pattern, start_coding_session,
    end_coding_session, give_daily_briefing
)
from commands.mj_phone import (
    handle_phone_command, is_phone_connected,
    reconnect_phone, start_notification_monitor
)
from brain.mj_personality import (
    on_session_start, on_session_end, handle_personality_command,
    start_checkin_thread, check_tiredness
)
from brain.mj_brain_upgrade import (
    handle_brain_command, learn_from_command, detect_mistake_signal,
    log_mistake, start_goal_reminder_loop, get_predictive_suggestion,
    think_before_acting, check_shortcut
)
from security.mj_security import (
    handle_security_command, log_activity, has_pending_confirmation,
    handle_confirmation_response, request_confirmation,
    needs_confirmation, check_voice_auth, get_activity_report
)
from utils.mj_hinglish import translate_hinglish_to_english, is_hinglish, preprocess_text_for_tts
from brain.mj_nlp import process as nlp_process, update_context, get_nlp_summary
from brain.mj_ml_brain import (
    initialize_ml, classify_intent_ml, learn_intent,
    record_behavior, predict_behavior, detect_feedback_signal,
    get_response_style_hint, check_system_anomaly,
    analyze_voice_emotion, handle_ml_command,
    _response_learner, get_current_mode
)
from brain.mj_autonomous import (
    handle_autonomous_command, start_autonomous_agent,
    handle_tired_detection, handle_high_temperature
)
from brain.mj_self_heal import (
    handle_self_heal_command, start_connectivity_monitor,
    start_midnight_self_heal, log_runtime_error,
    smart_listen, is_offline_mode, take_screenshot_healed,
    switch_to_keyboard_mode, run_file_with_autofix
)
from brain.nlp_integration import smart_route
from utils.helpers import clean_command, get_greeting, get_time, get_date
from utils.memory_manager import init_memory, save_conversation

# ── Start speech queue — only one voice at a time
start_speech_queue()

# ── Initialize memory database ────────────────────────────────────────────────
init_memory()

# ── Startup banner ────────────────────────────────────────────────────────────
print(f"{'='*45}")
print(f"   {ASSISTANT_NAME} - Your Personal Companion")
print(f"{'='*45}")
print(f"   🎤 Say 'Hey MJ' to wake up")
print(f"   👋 Say 'goodbye MJ' to exit")
print(f"   🧠 Say 'clear memory' to reset chat")
print(f"   🕐 Say 'what time is it' for time")
print(f"   📅 Say 'what is today' for date")
print(f"{'='*45}\n")

# ── MJ greets Ankit with personalised morning check-in ───────────────────────
try:
    greeting = get_morning_checkin()
    speak(greeting)
except Exception as e:
    print(f"[Greeting error]: {e}")

# ── Wait for wake word ONCE ───────────────────────────────────────────────────
wait_for_wake_word()
try:
    speak(f"Hey {USER_NAME}! I'm awake. What do you need?")
except Exception as e:
    print(f"[Speak error]: {e}")

# Wait for MJ to finish speaking before mic opens
time.sleep(1.0)
print("✅ MJ is now active — listening continuously!")

# ── Start background services — each wrapped in try/except ──────────────
_started = set()  # track what's already started

def _start_once(name, fn, *args):
    if name in _started:
        return
    _started.add(name)
    try:
        fn(*args)
        print(f"✅ {name} started")
    except Exception as e:
        print(f"❌ {name} failed: {e}")

_start_once("System monitor",    start_system_monitor,      speak_bg)
_start_once("Reminder monitor",  start_reminder_monitor,    speak_bg)
_start_once("Goal tracker",      start_goal_reminder_loop,  speak_bg)
_start_once("Screen watch",      start_screen_watch,        speak_bg)
_start_once("Session start",     on_session_start,          speak_bg)
_start_once("Check-in thread",   start_checkin_thread,      speak_bg)
_start_once("Predictive AI",     start_predictor,           speak_bg, ask_ai)
_start_once("Connectivity",      start_connectivity_monitor,speak_bg)
_start_once("Self-heal",         start_midnight_self_heal,  ask_ai, speak_bg)
_start_once("Autonomous agent",  start_autonomous_agent,    speak_bg, ask_ai)
_start_once("ML Brain",          initialize_ml,             speak_bg)
_start_once("Long memory",       start_memory_background,   speak_bg, ask_ai)

try:
    if is_phone_connected():
        _start_once("Phone monitor", start_notification_monitor, speak_bg)
        print("📱 Phone connected!")
    else:
        print("📱 Phone not connected — say 'connect phone' to connect")
except Exception:
    print("📱 Phone check skipped")

# Session greeting in background — don't block mic
threading.Thread(
    target=lambda: get_session_greeting(speak_bg),
    daemon=True
).start()

# ── Short-term action memory ──────────────────────────────────────────────────
# Stores the real result of the last system command so Ollama never
# hallucinates paths, filenames, or statuses on follow-up questions.
last_action_context = ""

# ── Main Loop — stays awake forever until goodbye ─────────────────────────────
while True:
    try:
        command = smart_listen()

        # Nothing heard — keep listening silently
        if not command or command.strip() == "":
            continue

        # Clean command — remove "MJ", "hey MJ", filler words
        command = clean_command(command)

        if not command or command.strip() == "":
            continue

        # ── Full NLP Pipeline ─────────────────────────────────────────
        nlp = nlp_process(command, last_result=last_action_context)

        # ── ML Intent Classification (more accurate than rules) ───────
        ml_intent, ml_conf = classify_intent_ml(command)
        if ml_intent and ml_conf > nlp.get('confidence', 0):
            nlp['intent']     = ml_intent
            nlp['confidence'] = ml_conf
            print(f'[ML] Override intent: {ml_intent} ({ml_conf:.0%})')
        print(f"[NLP]: {get_nlp_summary(nlp)}")

        # Use normalized command (intent-resolved, pronoun-resolved)
        command = nlp['normalized']

        # Inject tone hint into context for MJ's next AI response
        if nlp['tone_hint']:
            last_action_context = nlp['tone_hint']

        # ── Fully pause during voice enrollment ──────────────────────
        # Enrollment needs exclusive mic access — main loop must wait
        try:
            import security.mj_security as _sec
            if _sec.ENROLLMENT_ACTIVE:
                print("[Main]: Paused — voice enrollment in progress...")
                while _sec.ENROLLMENT_ACTIVE:
                    time.sleep(0.3)
                print("[Main]: Enrollment done — resuming listening.")
                continue
        except Exception:
            pass

        print(f"\n[You]: {command}")

        # ── Exit ──────────────────────────────────────────────────
        if any(phrase in command for phrase in [
            "goodbye", "bye", "goodbye mj", "bye mj",
            "exit", "quit", "turn off",
            "shut yourself down", "goodnight mj"
        ]):
            on_session_end(speak)
            sys.exit(0)

        # ── Time ──────────────────────────────────────────────────
        elif any(p in command for p in [
            "what time", "current time",
            "tell me the time", "what is the time"
        ]):
            reply = f"It's {get_time()}"
            speak(reply)
            save_conversation(command, reply)
            last_action_context = ""

        # ── Date ──────────────────────────────────────────────────
        elif any(p in command for p in [
            "what date", "today's date", "current date",
            "what is today", "what day is it"
        ]):
            reply = f"Today is {get_date()}"
            speak(reply)
            save_conversation(command, reply)
            last_action_context = ""

        # ── Clear Memory ──────────────────────────────────────────
        elif any(p in command for p in [
            "clear memory", "reset memory", "forget everything"
        ]):
            clear_history()
            last_action_context = ""
            speak("Done, conversation cleared. I still remember the important stuff though.")

        # ── System Commands ───────────────────────────────────────
        else:
            # Try system commands first, then agent commands
            # ── 0. Check for pending confirmation first ───────────────
            if has_pending_confirmation():
                handled = handle_confirmation_response(command, speak)
                if handled:
                    log_activity('CONFIRM_RESPONSE', command)
                    continue

            # ── 0.5 Check learned shortcuts first ────────────────────
            shortcut = check_shortcut(command)
            if shortcut:
                command = shortcut
                print(f'[Shortcut]: {shortcut}')

            # ── 0.6 Think before acting on complex commands ───────────
            should_act, reasoning, clarification = think_before_acting(
                command, last_action_context, ask_ai
            )
            if clarification:
                speak(clarification)
                continue

            # ── 0.7 Check for mistake signal ──────────────────
            if detect_mistake_signal(command):
                log_mistake(command, last_action_context)

            # ── NLP Smart Router — first pass ────────────────────────
            smart_result = smart_route(
                command, speak, ask_ai, execute_command
            )
            if smart_result:
                speak(smart_result)
                save_conversation(command, smart_result)
                last_action_context = f'My last action result: {smart_result}'
                update_context(command, smart_result, nlp.get('entities'))
                continue

            # ── 0. Handle mic commands ───────────────────────────────
            if any(p in command for p in [
                "calibrate mic", "calibrate microphone",
                "test mic", "test microphone"
            ]):
                if 'calibrate' in command:
                    result = calibrate_mic(speak)
                else:
                    result = test_microphone(speak)
                speak(result)
                continue

            # ── 1. Handle security commands ───────────────────────────────────────────
            result = handle_security_command(command, speak_fn=speak, ask_ai_fn=ask_ai)

            # ── 2. Check voice auth for sensitive commands ────────────
            if not result and not check_voice_auth(command, speak):
                log_activity('BLOCKED', command, 'Voice auth failed')
                continue

            # ── 3. Check if command needs confirmation ────────────────
            if not result and needs_confirmation(command):
                def _do_execute(cmd=command):
                    r = execute_command(cmd, speak_fn=speak, ask_ai_fn=ask_ai)
                    if r: speak(r)
                    log_activity('EXECUTED_AFTER_CONFIRM', cmd, r)
                request_confirmation(command, speak, _do_execute)
                continue

            # ── 4. Normal command execution ───────────────────────────
            if not result:
                result = execute_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_agent_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_whatsapp_reader_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_brain_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_vision_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_personality_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_phone_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_predictive_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_deep_vision_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_memory_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_self_heal_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_autonomous_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
            if not result:
                result = handle_ml_command(command, speak_fn=speak, ask_ai_fn=ask_ai)

            if result:
                # Speak real result directly — MJ/Ollama not involved
                speak(result)
                save_conversation(command, result)

                # Save for follow-up context so MJ answers correctly
                last_action_context = f"My last action result: {result}"
                print(f"[Context saved]: {last_action_context}")

            else:
                # ── MJ AI Response ────────────────────────────────
                # Inject last action context if available
                if last_action_context:
                    contextual_prompt = (
                        f"[SYSTEM CONTEXT - ground truth, do NOT guess or fabricate]\n"
                        f"{last_action_context}\n\n"
                        f"[USER]: {command}"
                    )
                    print(f"[Context injected into MJ prompt]")
                else:
                    contextual_prompt = command

                # ── Smart fallback — try harder before giving up ──────
                # If command looks like a system task but wasn't handled,
                # ask MJ to clarify rather than hallucinate doing it
                FAKE_ACTION_RISK = [
                    "whatsapp", "send message to", "create folder",
                    "create file", "delete file", "move file",
                ]
                is_risky = any(w in command for w in FAKE_ACTION_RISK)

                if is_risky:
                    # Give one more chance — retry execute + agent
                    from commands.system_tasks import execute_command
                    from commands.mj_agent import handle_agent_command
                    retry = execute_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
                    if not retry:
                        retry = handle_agent_command(command, speak_fn=speak, ask_ai_fn=ask_ai)
                    if retry:
                        speak(retry)
                        save_conversation(command, retry)
                        last_action_context = f"My last action result: {retry}"
                        continue
                    else:
                        speak("I couldn't understand that fully. Can you say it again?")
                        last_action_context = ""
                        continue

                # Check if feedback on last response
                feedback = detect_feedback_signal(command)
                if feedback == 'positive' and last_action_context:
                    _response_learner.record_positive(command, last_action_context)
                elif feedback == 'negative' and last_action_context:
                    _response_learner.record_negative(command, last_action_context)

                reply = ask_ai(contextual_prompt)
                speak(reply)
                save_conversation(command, reply)

                # Check if user said something MJ should follow up on
                check_for_follow_up_worthy(command)

                # Clear after one follow-up
                last_action_context = ""

        # Wait for MJ to finish speaking before listening again
        time.sleep(0.5)


    except KeyboardInterrupt:
        print("\n\n[Ctrl+C detected — shutting down]")
        speak("Take care Ankit. I'm always here.")
        sys.exit(0)

    except Exception as e:
        print(f"[Error]: {e}")
        # Log for self-diagnosis
        try:
            log_runtime_error(e, 'main', command if 'command' in dir() else 'unknown')
        except Exception:
            pass
        speak("Something went wrong. I've logged it and will fix it.")
        continue