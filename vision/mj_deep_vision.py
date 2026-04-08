# vision/mj_deep_vision.py
# MJ — Deep Vision Module
# 1. Read ANY document — PDF, image, screenshot — summarize & answer questions
# 2. Watch YouTube video — extract transcript — give notes
# 3. Monitor code editor — spot errors in real time
# 4. Read WhatsApp screen in real time

import os
import re
import json
import time
import subprocess
import threading
import webbrowser
from datetime import datetime

HOME        = os.path.expanduser("~")
VISION_DIR  = os.path.join(HOME, ".mj_deep_vision")
os.makedirs(VISION_DIR, exist_ok=True)

NOTES_DIR   = os.path.join(HOME, "Desktop", "MJ_Notes")
os.makedirs(NOTES_DIR, exist_ok=True)


# ══════════════════════════════════════════════════════════════════════════════
#  🛠️  CORE HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def _run(cmd, timeout=30, input_data=None):
    """Run shell command safely."""
    try:
        r = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=timeout, input=input_data
        )
        return r.stdout.strip(), r.returncode
    except subprocess.TimeoutExpired:
        return "Timeout", -1
    except Exception as e:
        return str(e), -1


def _screenshot(path=None):
    """Take a screenshot and return path."""
    if not path:
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"/tmp/mj_vision_{ts}.png"
    _run(["gnome-screenshot", "-f", path])
    if not os.path.exists(path):
        _run(["scrot", path])
    return path if os.path.exists(path) else None


def _ocr(image_path, psm=6):
    """Run tesseract OCR on image. Returns extracted text."""
    out, code = _run(
        ["tesseract", image_path, "stdout",
         "--psm", str(psm), "--oem", "3",
         "-l", "eng"],
        timeout=20
    )
    return out if code == 0 else ""


def _ask_ollama(prompt, context="", model="llava"):
    """Ask Ollama with optional image context."""
    import ollama
    try:
        if context:
            full_prompt = f"{context}\n\n{prompt}"
        else:
            full_prompt = prompt
        r = ollama.chat(
            model=model,
            messages=[{"role": "user", "content": full_prompt}]
        )
        return r["message"]["content"]
    except Exception:
        # Fallback to text model
        try:
            r = ollama.chat(
                model="llama3.2",
                messages=[{"role": "user", "content": f"{context}\n\n{prompt}"}]
            )
            return r["message"]["content"]
        except Exception as e:
            return f"AI error: {e}"


# ══════════════════════════════════════════════════════════════════════════════
#  📄 1. READ ANY DOCUMENT
#  PDF, image, screenshot — read, summarize, answer questions
# ══════════════════════════════════════════════════════════════════════════════

def read_pdf(path, ask_ai_fn=None):
    """Extract text from PDF and summarize."""
    # Try pdftotext first (best quality)
    out, code = _run(["pdftotext", path, "-"], timeout=30)
    if code != 0 or not out:
        # Fallback: convert to image then OCR
        img_path = f"/tmp/mj_pdf_{int(time.time())}.png"
        _run(["pdftoppm", "-r", "200", "-png", "-singlefile", path, img_path.replace(".png","")])
        if os.path.exists(img_path):
            out = _ocr(img_path)

    if not out or len(out.strip()) < 10:
        return "Could not read this PDF. Make sure it's not scanned/locked."

    text = out[:4000]  # limit for AI context

    if ask_ai_fn:
        summary = ask_ai_fn(
            f"Summarize this document clearly in simple points. "
            f"Max 5 key points, speak naturally:\n\n{text}",
            use_history=False
        )
        return summary

    return f"Document text: {text[:500]}..."


def read_image_document(path, question=None, ask_ai_fn=None):
    """
    Read any image — photo of notes, screenshot, document photo.
    Uses OCR + AI to understand and answer questions about it.
    """
    # Enhance image for better OCR
    enhanced = f"/tmp/mj_enhanced_{int(time.time())}.png"
    _run([
        "convert", path,
        "-resize", "200%",
        "-sharpen", "0x1",
        "-contrast",
        enhanced
    ])

    img = enhanced if os.path.exists(enhanced) else path
    text = _ocr(img, psm=6)

    if not text or len(text.strip()) < 5:
        text = _ocr(img, psm=11)  # try different layout mode

    if not text:
        return "Couldn't read any text from this image."

    if ask_ai_fn:
        if question:
            prompt = (
                f"Based on this text from an image: '{text}'\n"
                f"Answer this question: {question}\n"
                f"Be concise and clear."
            )
        else:
            prompt = (
                f"This text was extracted from an image/document:\n{text}\n\n"
                f"Summarize the key information in 3-4 sentences naturally."
            )
        return ask_ai_fn(prompt, use_history=False)

    return text[:500]


def read_screen_document(speak_fn, ask_ai_fn, question=None):
    """
    Screenshot current screen and read/understand what's on it.
    'MJ read what's on my screen'
    'MJ what does this document say'
    'MJ explain this error'
    """
    speak_fn("Taking a screenshot of your screen...")
    path = _screenshot()

    if not path:
        return "Couldn't take screenshot."

    speak_fn("Reading it now...")
    text = _ocr(path)

    if not text or len(text.strip()) < 10:
        return "Nothing readable on screen right now."

    if ask_ai_fn:
        prompt = question or (
            "What is shown on this screen? "
            "If there's an error, explain it and suggest a fix. "
            "If it's a document or code, summarize it. "
            "Be concise — max 3 sentences."
        )
        answer = ask_ai_fn(
            f"Screen content:\n{text[:3000]}\n\nQuestion: {prompt}",
            use_history=False
        )
        speak_fn(answer)
        return answer

    speak_fn(text[:300])
    return text[:300]


def read_any_file(filepath, ask_ai_fn=None, question=None):
    """
    Auto-detect file type and read it.
    Handles: PDF, PNG, JPG, TXT, PY, JS, HTML, CSV, DOCX
    """
    if not os.path.exists(filepath):
        # Try Desktop
        desk_path = os.path.join(HOME, "Desktop", filepath)
        if os.path.exists(desk_path):
            filepath = desk_path
        else:
            return f"File not found: {filepath}"

    ext = filepath.lower().split(".")[-1]

    if ext == "pdf":
        return read_pdf(filepath, ask_ai_fn)

    elif ext in ["png", "jpg", "jpeg", "bmp", "webp"]:
        return read_image_document(filepath, question, ask_ai_fn)

    elif ext in ["txt", "py", "js", "html", "css", "java", "cpp", "c", "md"]:
        with open(filepath, encoding="utf-8", errors="ignore") as f:
            content = f.read()
        if ask_ai_fn:
            prompt = question or f"Summarize or explain this {ext} file in simple terms."
            return ask_ai_fn(
                f"File content:\n{content[:3000]}\n\n{prompt}",
                use_history=False
            )
        return content[:500]

    elif ext == "csv":
        with open(filepath, encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()[:20]
        preview = "".join(lines)
        if ask_ai_fn:
            return ask_ai_fn(
                f"This is CSV data:\n{preview}\nDescribe what this data contains.",
                use_history=False
            )
        return preview

    elif ext == "docx":
        out, code = _run(["python3", "-c",
            f"import docx; d=docx.Document('{filepath}'); "
            f"print('\\n'.join([p.text for p in d.paragraphs]))"],
            timeout=15
        )
        if code == 0 and out:
            if ask_ai_fn:
                return ask_ai_fn(
                    f"Document content:\n{out[:3000]}\nSummarize this document.",
                    use_history=False
                )
            return out[:500]
        return "Could not read DOCX. Run: pip install python-docx"

    return f"Unsupported file type: {ext}"


# ══════════════════════════════════════════════════════════════════════════════
#  🎥 2. WATCH YOUTUBE VIDEO — extract transcript — give notes
# ══════════════════════════════════════════════════════════════════════════════

def get_youtube_transcript(url_or_query, ask_ai_fn=None, speak_fn=None):
    """
    Get YouTube video transcript and generate smart notes.
    'MJ summarize this YouTube video'
    'MJ take notes from this Python tutorial'
    """
    if speak_fn:
        speak_fn("Fetching video transcript. Give me a moment...")

    # If it's a search query not a URL — find the video first
    if not url_or_query.startswith("http"):
        query   = url_or_query.replace(" ", "+")
        url_or_query = f"https://www.youtube.com/results?search_query={query}"

    # Try yt-dlp to get transcript
    transcript = _get_transcript_ytdlp(url_or_query)

    # Fallback: youtube-transcript-api
    if not transcript:
        transcript = _get_transcript_api(url_or_query)

    if not transcript:
        if speak_fn:
            speak_fn("Couldn't get transcript. Opening video in browser instead.")
        webbrowser.open(url_or_query)
        return "No transcript available. Opened in browser."

    if speak_fn:
        speak_fn("Got the transcript! Making notes now...")

    if ask_ai_fn:
        notes = ask_ai_fn(
            f"Create clear study notes from this video transcript. "
            f"Format as: Key Points, Main Concepts, Important Details. "
            f"Keep it concise and useful for studying.\n\n"
            f"Transcript:\n{transcript[:4000]}",
            use_history=False
        )

        # Save notes to file
        ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
        note_path = os.path.join(NOTES_DIR, f"video_notes_{ts}.txt")
        with open(note_path, "w") as f:
            f.write(f"Video: {url_or_query}\n")
            f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
            f.write("=" * 50 + "\n\n")
            f.write(notes)

        if speak_fn:
            speak_fn(f"Notes saved to Desktop MJ_Notes folder!")
            # Speak a quick summary
            summary = ask_ai_fn(
                f"Give a 2 sentence spoken summary of this video: {notes}",
                use_history=False
            )
            speak_fn(summary)

        return f"Notes saved: {note_path}\n\n{notes[:500]}"

    return transcript[:500]


def _get_transcript_ytdlp(url):
    """Get transcript using yt-dlp."""
    try:
        out_path = f"/tmp/mj_yt_{int(time.time())}"
        out, code = _run([
            "yt-dlp",
            "--write-auto-sub",
            "--skip-download",
            "--sub-format", "vtt",
            "-o", out_path,
            url
        ], timeout=30)

        # Find the subtitle file
        import glob
        files = glob.glob(f"{out_path}*.vtt")
        if files:
            with open(files[0]) as f:
                vtt = f.read()
            # Clean VTT format
            text = re.sub(r'\d{2}:\d{2}:\d{2}\.\d+ --> .*\n', '', vtt)
            text = re.sub(r'WEBVTT\n.*\n', '', text)
            text = re.sub(r'<[^>]+>', '', text)
            text = re.sub(r'\n+', ' ', text).strip()
            return text if len(text) > 50 else None
    except Exception as e:
        print(f"[yt-dlp transcript error]: {e}")
    return None


def _get_transcript_api(url):
    """Get transcript using youtube-transcript-api."""
    try:
        # Extract video ID
        vid_match = re.search(r"(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})", url)
        if not vid_match:
            return None
        vid_id = vid_match.group(1)

        from youtube_transcript_api import YouTubeTranscriptApi
        transcript = YouTubeTranscriptApi.get_transcript(vid_id)
        text = " ".join([t["text"] for t in transcript])
        return text if len(text) > 50 else None
    except Exception as e:
        print(f"[Transcript API error]: {e}")
    return None


# ══════════════════════════════════════════════════════════════════════════════
#  💻 3. MONITOR CODE EDITOR — spot errors in real time
# ══════════════════════════════════════════════════════════════════════════════

_code_monitor_active = False
_last_error_hash     = ""


def get_vscode_content():
    """Try to get active file content from VS Code."""
    # Method 1: Read currently open file via VS Code CLI
    out, code = _run(
        ["code", "--list-extensions"],
        timeout=5
    )

    # Method 2: Screenshot VS Code and OCR it
    path = _screenshot()
    if path:
        text = _ocr(path, psm=6)
        return text
    return ""


def analyze_code_for_errors(code_text, ask_ai_fn):
    """Ask AI to find errors in code."""
    if len(code_text.strip()) < 20:
        return None

    result = ask_ai_fn(
        f"Look at this code and tell me if there are any errors, bugs, "
        f"or problems. If yes, explain briefly what's wrong and how to fix it. "
        f"If no errors, just say 'Code looks fine'. Be very concise.\n\n{code_text[:2000]}",
        use_history=False
    )
    return result


def start_code_monitor(speak_fn, ask_ai_fn, interval=60):
    """
    Background thread — watches VS Code for errors every minute.
    'Bro you have a syntax error on line 42'
    """
    global _code_monitor_active, _last_error_hash

    if _code_monitor_active:
        return "Code monitor already running."

    _code_monitor_active = True

    def _loop():
        global _code_monitor_active, _last_error_hash
        speak_fn("Code monitor started. I'll watch for errors as you code.")

        while _code_monitor_active:
            try:
                # Check if VS Code is open
                ps_out, _ = _run(["pgrep", "-f", "code"])
                if not ps_out:
                    time.sleep(interval)
                    continue

                # Get screen content
                code_text = get_vscode_content()
                if not code_text or len(code_text.strip()) < 30:
                    time.sleep(interval)
                    continue

                # Hash to avoid repeating same analysis
                import hashlib
                content_hash = hashlib.md5(code_text[:500].encode()).hexdigest()

                if content_hash == _last_error_hash:
                    time.sleep(interval)
                    continue

                _last_error_hash = content_hash

                # Analyze for errors
                analysis = analyze_code_for_errors(code_text, ask_ai_fn)

                if analysis and "fine" not in analysis.lower() and \
                   "no error" not in analysis.lower():
                    speak_fn(f"Hey Ankit! I spotted something in your code: {analysis[:150]}")

            except Exception as e:
                print(f"[Code monitor error]: {e}")

            time.sleep(interval)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return "Code monitor started!"


def stop_code_monitor():
    global _code_monitor_active
    _code_monitor_active = False
    return "Code monitor stopped."


def explain_code_on_screen(speak_fn, ask_ai_fn):
    """
    Screenshot VS Code → read code → explain it.
    'MJ explain this code'
    """
    speak_fn("Let me look at your code...")
    path = _screenshot()

    if not path:
        return "Couldn't capture screen."

    text = _ocr(path)
    if not text:
        return "Couldn't read code from screen."

    explanation = ask_ai_fn(
        f"Explain this code simply in 3-4 sentences. "
        f"What does it do? Any obvious issues?\n\n{text[:2000]}",
        use_history=False
    )
    speak_fn(explanation)
    return explanation


def fix_code_on_screen(speak_fn, ask_ai_fn):
    """
    Screenshot VS Code → read code → find + fix errors → save fixed version.
    'MJ fix this code'
    """
    speak_fn("Reading your code to find issues...")
    path = _screenshot()

    if not path:
        return "Couldn't capture screen."

    text = _ocr(path)
    if not text or len(text) < 20:
        return "Couldn't read code. Make sure VS Code is open and visible."

    speak_fn("Analyzing for errors...")
    fixed = ask_ai_fn(
        f"This code has errors. Fix it and return ONLY the corrected code:\n\n{text[:2000]}",
        use_history=False
    )

    # Save fixed code to Desktop
    ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
    save_path = os.path.join(HOME, "Desktop", f"mj_fixed_code_{ts}.py")
    with open(save_path, "w") as f:
        f.write(fixed)

    # Open in VS Code
    subprocess.Popen(["code", save_path])
    speak_fn(f"Fixed code saved and opened in VS Code!")
    return f"Fixed code saved to Desktop as mj_fixed_code_{ts}.py"


# ══════════════════════════════════════════════════════════════════════════════
#  📱 4. READ WHATSAPP SCREEN IN REAL TIME
# ══════════════════════════════════════════════════════════════════════════════

_wa_watch_active  = False
_wa_last_messages = set()


def read_whatsapp_screen_now(speak_fn, ask_ai_fn=None):
    """
    Screenshot WhatsApp → OCR → extract messages → read aloud + suggest reply.
    More accurate than dumpsys method.
    """
    # Check WhatsApp is open
    ps_out, _ = _run(["pgrep", "-f", "whatsapp"])
    if not ps_out:
        return "WhatsApp is not open. Say 'open whatsapp' first."

    speak_fn("Reading WhatsApp screen...")

    # Bring WhatsApp to foreground
    _run(["wmctrl", "-a", "WhatsApp"])
    time.sleep(0.5)

    path = _screenshot()
    if not path:
        return "Couldn't capture WhatsApp screen."

    text = _ocr(path, psm=6)
    if not text:
        return "Couldn't read WhatsApp. Make sure it's visible on screen."

    # Extract messages from OCR text
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    # Filter out UI elements
    UI_JUNK = [
        "type a message", "search", "whatsapp", "unread",
        "favourites", "groups", "online", "typing", "archived",
        "today", "yesterday", "⚙", "📎", "😊"
    ]
    messages = []
    for line in lines:
        if len(line) > 5 and not any(j in line.lower() for j in UI_JUNK):
            # Check if it looks like a timestamp
            if not re.match(r'^\d{1,2}:\d{2}$', line):
                messages.append(line)

    if not messages:
        return "No readable messages found on WhatsApp screen."

    # Speak last 3 messages
    recent = messages[-3:]
    for msg in recent:
        speak_fn(msg)
        time.sleep(0.4)

    # Suggest reply using AI
    if ask_ai_fn and recent:
        last_msg = recent[-1]
        # Check if it's not our own message
        reply = ask_ai_fn(
            f"Someone sent this WhatsApp message: '{last_msg}'\n"
            f"Suggest ONE natural short reply in 1 sentence. "
            f"Just the reply text, nothing else.",
            use_history=False
        )
        speak_fn(f"Suggested reply: {reply}")
        return f"Read messages. Suggested reply: {reply}"

    return f"Read {len(recent)} message(s) from screen."


def start_whatsapp_screen_watch(speak_fn, ask_ai_fn=None, interval=20):
    """
    Watch WhatsApp screen continuously — read new messages as they appear.
    """
    global _wa_watch_active, _wa_last_messages

    if _wa_watch_active:
        return "WhatsApp screen watch already running."

    _wa_watch_active = True

    def _loop():
        global _wa_watch_active, _wa_last_messages
        speak_fn("WhatsApp screen watch started. I'll read new messages as they arrive.")

        while _wa_watch_active:
            try:
                # Only watch if WhatsApp is in foreground
                active_out, _ = _run(
                    ["xdotool", "getactivewindow", "getwindowname"],
                    timeout=3
                )
                if "whatsapp" not in active_out.lower():
                    time.sleep(interval)
                    continue

                path = _screenshot()
                if not path:
                    time.sleep(interval)
                    continue

                text   = _ocr(path, psm=6)
                lines  = set(
                    l.strip() for l in text.split("\n")
                    if l.strip() and len(l.strip()) > 5
                )
                new    = lines - _wa_last_messages

                if new and _wa_last_messages:
                    for msg in list(new)[:2]:
                        if not any(j in msg.lower() for j in [
                            "type a message", "whatsapp", "search"
                        ]):
                            speak_fn(f"New message: {msg}")

                _wa_last_messages = lines

            except Exception as e:
                print(f"[WA screen watch error]: {e}")

            time.sleep(interval)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    return "WhatsApp screen watch started."


def stop_whatsapp_screen_watch():
    global _wa_watch_active
    _wa_watch_active = False
    return "WhatsApp screen watch stopped."


# ══════════════════════════════════════════════════════════════════════════════
#  📝 SMART NOTE MAKER — from any source
# ══════════════════════════════════════════════════════════════════════════════

def make_notes_from_screen(speak_fn, ask_ai_fn, topic=None):
    """
    Screenshot current screen → understand → make study notes → save.
    'MJ make notes from what's on my screen'
    'MJ save notes about this topic'
    """
    speak_fn("Reading your screen to make notes...")
    path = _screenshot()

    if not path:
        return "Couldn't capture screen."

    text = _ocr(path)
    if not text or len(text.strip()) < 20:
        return "Not enough content on screen to make notes."

    subject = topic or "Screen Content"
    notes   = ask_ai_fn(
        f"Create clear, organized study notes from this content about '{subject}'. "
        f"Include: Key Points, Important Details, Summary. "
        f"Make it easy to review later.\n\n{text[:3000]}",
        use_history=False
    )

    ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename  = re.sub(r'[^\w]', '_', subject)[:30]
    save_path = os.path.join(NOTES_DIR, f"{filename}_{ts}.txt")

    with open(save_path, "w") as f:
        f.write(f"Topic: {subject}\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write("=" * 50 + "\n\n")
        f.write(notes)

    subprocess.Popen(["code", save_path])
    speak_fn(f"Notes saved and opened in VS Code!")
    return f"Notes saved: {save_path}"


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_deep_vision_command(command, speak_fn=None, ask_ai_fn=None):
    """Route all deep vision commands. Returns response or None."""
    c = command.lower().strip()

    # ── Read screen ───────────────────────────────────────────────────────────
    if any(p in c for p in [
        "read my screen", "what's on screen", "read screen",
        "what does this say", "explain this screen",
        "read what's on", "what is on my screen"
    ]):
        if speak_fn and ask_ai_fn:
            return read_screen_document(speak_fn, ask_ai_fn)

    # ── Read file ─────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "read file", "read this file", "read document",
        "open and read", "summarize file", "what's in this file"
    ]):
        file_match = re.search(r"([a-zA-Z0-9_\-\.]+\.\w+)", c)
        if file_match and ask_ai_fn:
            return read_any_file(file_match.group(1), ask_ai_fn)
        elif speak_fn:
            speak_fn("Which file? Say the filename like 'read file notes.pdf'")

    # ── YouTube notes ─────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "youtube notes", "notes from video", "summarize video",
        "watch this video", "take notes from", "video summary",
        "notes from youtube"
    ]):
        # Extract URL or search query
        url_match = re.search(r"(https?://\S+)", command)
        if url_match:
            query = url_match.group(1)
        else:
            # Remove command words to get topic
            query = c
            for word in ["youtube notes", "notes from video", "summarize video",
                         "take notes from", "video summary", "notes from youtube",
                         "watch this video about"]:
                query = query.replace(word, "").strip()

        if query and speak_fn and ask_ai_fn:
            return get_youtube_transcript(query, ask_ai_fn, speak_fn)

    # ── Code monitor ──────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "start code monitor", "watch my code",
        "monitor my code", "check my code for errors",
        "watch for errors"
    ]):
        if speak_fn and ask_ai_fn:
            return start_code_monitor(speak_fn, ask_ai_fn)

    elif any(p in c for p in [
        "stop code monitor", "stop watching code"
    ]):
        return stop_code_monitor()

    elif any(p in c for p in [
        "explain this code", "explain my code",
        "what does this code do", "explain code on screen"
    ]):
        if speak_fn and ask_ai_fn:
            return explain_code_on_screen(speak_fn, ask_ai_fn)

    elif any(p in c for p in [
        "fix this code", "fix my code",
        "fix code on screen", "fix the error"
    ]):
        if speak_fn and ask_ai_fn:
            return fix_code_on_screen(speak_fn, ask_ai_fn)

    # ── WhatsApp screen ───────────────────────────────────────────────────────
    elif any(p in c for p in [
        "read whatsapp screen", "read whatsapp messages from screen",
        "whatsapp screen", "read messages on screen"
    ]):
        if speak_fn:
            return read_whatsapp_screen_now(speak_fn, ask_ai_fn)

    elif any(p in c for p in [
        "watch whatsapp screen", "start whatsapp screen watch",
        "monitor whatsapp screen"
    ]):
        if speak_fn:
            return start_whatsapp_screen_watch(speak_fn, ask_ai_fn)

    elif "stop whatsapp screen" in c:
        return stop_whatsapp_screen_watch()

    # ── Notes from screen ─────────────────────────────────────────────────────
    elif any(p in c for p in [
        "make notes", "save notes", "take notes",
        "notes from screen", "create notes from"
    ]):
        topic_match = re.search(
            r"(?:notes about|notes on|notes from)\s+(.+)", c
        )
        topic = topic_match.group(1) if topic_match else None
        if speak_fn and ask_ai_fn:
            return make_notes_from_screen(speak_fn, ask_ai_fn, topic)

    return None