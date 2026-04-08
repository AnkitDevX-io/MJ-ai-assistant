# 🤖 MJ — Personal AI Voice Assistant for Ubuntu/Linux

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue?style=for-the-badge&logo=python"/>
  <img src="https://img.shields.io/badge/Platform-Ubuntu%20%7C%20Kali%20Linux-orange?style=for-the-badge&logo=linux"/>
  <img src="https://img.shields.io/badge/AI-Ollama%20(Local%20LLM)-green?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/Voice-Piper%20TTS-purple?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/License-MIT-red?style=for-the-badge"/>
</p>

> A fully offline-capable, voice-controlled personal AI assistant for Linux — like Alexa or Siri but running locally on your machine. Built with Python, Ollama, Piper TTS, and Google Speech Recognition.

---

## ✨ Features

- 🎤 **Wake word detection** — Say "Hey MJ" to activate
- 🧠 **Local AI brain** — Powered by Ollama (runs 100% offline)
- 🔊 **Natural voice** — Piper TTS with espeak fallback
- 🎵 **Music playback** — Play any song via YouTube (mpv + yt-dlp)
- 📱 **WhatsApp automation** — Send messages by voice
- 🖥️ **App control** — Open/close any application by voice
- 🌐 **Web control** — Open websites, search Google by voice
- 💾 **Conversation memory** — Remembers your chat history (SQLite)
- 🔇 **Alexa/Siri mic technique** — Mic blocked while speaking, no self-capture
- 🛡️ **ALSA noise suppression** — Clean terminal output

---

## 🗂️ Project Structure 

ai_friend/
├── main.py                  # Entry point — main loop
├── config.py                # Assistant name, user name, model config
├── brain/
│   └── ai_brain.py          # Ollama LLM integration + memory
├── voice/
│   ├── listen.py            # Speech recognition (Google STT)
│   ├── speak.py             # Text-to-speech (Piper / gTTS / espeak)
│   └── wake_word.py         # Wake word detection
├── commands/
│   └── system_tasks.py      # All voice commands (apps, music, web, etc.)
├── utils/
│   ├── helpers.py           # Time, date, greeting utilities
│   ├── memory_manager.py    # SQLite conversation history
│   └── alsa_suppress.py     # Suppress ALSA/JACK spam
└── memory/
└── memory.db            # Auto-created conversation database

---

## 🖥️ System Requirements

| Component | Requirement |
|-----------|-------------|
| OS | Ubuntu / Kali Linux / Debian-based |
| Python | 3.10 or higher |
| RAM | 4GB minimum (8GB recommended for LLM) |
| Mic | Any USB, Type-C, or built-in microphone |
| Internet | Required for Google STT (speech recognition) |
| Ollama | Required for AI responses (local LLM) |

---

## ⚡ Installation

### 1. Clone the repository

```bash

---

## 🖥️ System Requirements

| Component | Requirement |
|-----------|-------------|
| OS | Ubuntu / Kali Linux / Debian-based |
| Python | 3.10 or higher |
| RAM | 4GB minimum (8GB recommended for LLM) |
| Mic | Any USB, Type-C, or built-in microphone |
| Internet | Required for Google STT (speech recognition) |
| Ollama | Required for AI responses (local LLM) |

---

## ⚡ Installation

### 1. Clone the repository

```bash
git clone https://github.com/AnkitDevX-io/MJ-ai-assistant.git
cd MJ-ai-assistant
```

### 2. Create virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python dependencies

```bash
pip install speechrecognition pyaudio ollama gtts pyautogui python-xlib --break-system-packages
```

### 4. Install system dependencies

```bash
sudo apt update
sudo apt install -y espeak mpv python3-tk scrot portaudio19-dev
```

### 5. Install yt-dlp (for music)

```bash
sudo curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp
sudo chmod a+rx /usr/local/bin/yt-dlp
```

### 6. Install Ollama and pull a model

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3
```

### 7. Install Piper TTS (optional but recommended for natural voice)

```bash
pip install piper-tts --break-system-packages
mkdir -p ~/.local/share/piper
cd ~/.local/share/piper
wget https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx
wget https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx.json
```

---

## 🎤 Microphone Setup

Find your microphone device index:

```bash
python3 -c "
import speech_recognition as sr
mics = sr.Microphone.list_microphone_names()
for i, name in enumerate(mics):
    print(f'Index {i}: {name}')
" 2>/dev/null
```

Update `device_index` in both files to match your microphone:

**`voice/listen.py`:**
```python
MIC_DEVICE_INDEX = 9  # change to your mic index
```

**`voice/wake_word.py`:**
```python
with sr.Microphone(device_index=9) as source:  # change to your mic index
```

> **Tip:** Use `pulse` (usually index 10 or 19) for automatic routing — works with any headphone you plug in without changing code!

---

## ⚙️ Configuration

Edit `config.py` to set your name and preferred AI model:

```python
ASSISTANT_NAME = "MJ"      # assistant name
USER_NAME      = "Ankit"     # your name
MODEL_NAME     = "llama3"    # ollama model (llama3, mistral, phi3, etc.)
```

---

## 🚀 Running MJ

```bash
# Activate virtual environment
source .venv/bin/activate

# Run MJ (recommended — suppresses ALSA spam)
python main.py 2>/dev/null
```

Or create a launcher script:

```bash
# Create launcher
cat > ~/Desktop/MJ.sh << 'EOF'
#!/bin/bash
cd ~/Desktop/ai_friend
source .venv/bin/activate
python main.py 2>/dev/null
EOF

chmod +x ~/Desktop/MJ.sh

# Run
~/Desktop/MJ.sh
```

Or create an alias:

```bash
echo "alias MJ='cd ~/Desktop/ai_friend && source .venv/bin/activate && python main.py 2>/dev/null'" >> ~/.bashrc
source ~/.bashrc

# Now just type:
MJ
```

---

## 🗣️ Voice Commands

### 🎵 Music
| Say | Action |
|-----|--------|
| `"play Believer song"` | Plays song via YouTube |
| `"stop music"` | Stops playback |
| `"stop the song"` | Stops playback |

### 🖥️ Applications
| Say | Action |
|-----|--------|
| `"open calculator"` | Opens calculator |
| `"open terminal"` | Opens terminal |
| `"open vscode"` | Opens VS Code |
| `"open files"` | Opens file manager |
| `"open browser"` | Opens Firefox/Chrome |
| `"open telegram"` | Opens Telegram |
| `"open spotify"` | Opens Spotify |
| `"open discord"` | Opens Discord |
| `"close firefox"` | Closes Firefox |
| `"close spotify"` | Closes Spotify |
| `"close all applications"` | Closes all open apps |

### 🌐 Websites
| Say | Action |
|-----|--------|
| `"open youtube"` | Opens YouTube |
| `"open google"` | Opens Google |
| `"open github"` | Opens GitHub |
| `"open instagram"` | Opens Instagram |
| `"open whatsapp"` | Opens WhatsApp Web |
| `"open twitter"` | Opens Twitter |
| `"open linkedin"` | Opens LinkedIn |
| `"search quantum computing"` | Google search |

### 📱 WhatsApp
| Say | Action |
|-----|--------|
| `"whatsapp Rajesh and say hi"` | Sends WhatsApp message |
| `"send message to Priya saying good morning"` | Sends WhatsApp message |
| `"text Rahul hello"` | Sends WhatsApp message |

### 🖥️ System Controls
| Say | Action |
|-----|--------|
| `"take screenshot"` | Takes screenshot |
| `"lock screen"` | Locks screen |
| `"volume up"` | Increases volume 10% |
| `"volume down"` | Decreases volume 10% |
| `"mute"` | Toggles mute |
| `"power off"` | Shuts down laptop |
| `"restart"` | Restarts laptop |

### 🧠 AI & Memory
| Say | Action |
|-----|--------|
| `"what time is it"` | Tells current time |
| `"what is today"` | Tells current date |
| `"clear memory"` | Resets conversation history |
| `"write code for a calculator in Python"` | AI generates code |
| `"goodbye MJ"` | Exits MJ |

> Any other question → answered by local AI (Ollama)!

---

## 🏗️ How It Works

┌─────────────────────────────────────────────┐
│              MJ FLOW                       │
├─────────────────────────────────────────────┤
│  1. Start → MJ greets you                 │
│  2. Say "Hey MJ" → wake word detected     │
│  3. MJ stays AWAKE forever                │
│  4. Give any command freely                 │
│  5. MJ speaks response                    │
│     ↓                                       │
│  [MIC BLOCKED — Alexa/Siri technique]       │
│     ↓                                       │
│  6. MJ finishes + 4 sec echo cooldown       │
│  7. Mic opens → ready for next command      │
│  8. Say "goodbye MJ" to exit              │
└─────────────────────────────────────────────┘

### Voice Engine Priority

Internet available?
├── Yes → gTTS (Indian English accent) ✅
│         or edge-tts (Neural voice) ✅
└── No  → Piper TTS (offline) ✅
or espeak (always works) ✅

---

## 🔧 Troubleshooting

### Mic not working
```bash
# List all microphones
python3 -c "
import speech_recognition as sr
for i, name in enumerate(sr.Microphone.list_microphone_names()):
    print(f'Index {i}: {name}')
" 2>/dev/null

# Test specific index
python3 -c "
import speech_recognition as sr
with sr.Microphone(device_index=9) as s:
    print('Mic works!')
" 2>/dev/null
```

### ALSA spam in terminal
```bash
# Always run with:
python main.py 2>/dev/null
```

### Ollama not responding
```bash
# Start Ollama service
ollama serve

# Check available models
ollama list

# Pull a model if none installed
ollama pull llama3
```

### Music not playing
```bash
# Install mpv and yt-dlp
sudo apt install mpv
sudo curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp
sudo chmod a+rx /usr/local/bin/yt-dlp
```

### WhatsApp automation not working
```bash
pip install pyautogui python-xlib --break-system-packages
sudo apt install python3-tk scrot -y
```

---

## 📦 Dependencies

speechrecognition    # Google STT
pyaudio             # Microphone access
ollama              # Local LLM
gtts                # Google TTS
piper-tts           # Natural offline TTS
pyautogui           # WhatsApp automation
python-xlib         # Linux GUI automation
mpv                 # Music playback
yt-dlp              # YouTube audio
espeak              # TTS fallback

---

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first.

1. Fork the repo
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## 👨‍💻 Author

**Ankit** — Built with ❤️ on Kali Linux

> *"Your personal AI assistant that actually runs on your machine — no cloud, no subscription, just pure local AI power."*

---

## ⭐ Star this repo if MJ helped you!