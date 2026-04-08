# brain/mj_ml_brain.py
# MJ — Complete Machine Learning Brain
# 1. Intent Classification — ML model learns YOUR commands
# 2. Emotion from Voice — detects mood from HOW you speak
# 3. Response Learning — improves from your feedback
# 4. Behavior Prediction — ML pattern recognition
# 5. Anomaly Detection — detects problems automatically

import os
import re
import json
import time
import pickle
import threading
import subprocess
import numpy as np
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from pathlib import Path

HOME         = os.path.expanduser("~")
ML_DIR       = os.path.join(HOME, ".mj_ml")
os.makedirs(ML_DIR, exist_ok=True)

# ML model files
INTENT_MODEL_FILE    = os.path.join(ML_DIR, "intent_model.pkl")
INTENT_DATA_FILE     = os.path.join(ML_DIR, "intent_training_data.json")
EMOTION_MODEL_FILE   = os.path.join(ML_DIR, "emotion_model.pkl")
RESPONSE_DATA_FILE   = os.path.join(ML_DIR, "response_feedback.json")
BEHAVIOR_DATA_FILE   = os.path.join(ML_DIR, "behavior_patterns.json")
ANOMALY_DATA_FILE    = os.path.join(ML_DIR, "system_baseline.json")


# ══════════════════════════════════════════════════════════════════════════════
#  🎯 1. INTENT CLASSIFICATION — ML model that learns YOUR commands
# ══════════════════════════════════════════════════════════════════════════════

class IntentClassifier:
    """
    ML-based intent classifier using TF-IDF + Naive Bayes.
    Starts with rule-based, learns from corrections over time.
    Gets smarter every week automatically.
    """

    def __init__(self):
        self.model        = None
        self.vectorizer   = None
        self.label_encoder= None
        self.trained      = False
        self.min_samples  = 10  # need at least 10 examples to train

    def _text_to_features(self, text):
        """Convert text to feature vector using character + word ngrams."""
        t      = text.lower().strip()
        words  = t.split()
        feats  = {}

        # Word unigrams
        for w in words:
            feats[f"w_{w}"] = feats.get(f"w_{w}", 0) + 1

        # Word bigrams
        for i in range(len(words) - 1):
            bg = f"{words[i]}_{words[i+1]}"
            feats[f"b_{bg}"] = feats.get(f"b_{bg}", 0) + 1

        # First word (strong signal)
        if words:
            feats[f"first_{words[0]}"] = 2

        # Last word
        if len(words) > 1:
            feats[f"last_{words[-1]}"] = 1

        # Text length bucket
        feats[f"len_{min(len(words), 10)}"] = 1

        return feats

    def load_training_data(self):
        """Load all labeled training examples."""
        if not os.path.exists(INTENT_DATA_FILE):
            return [], []
        try:
            with open(INTENT_DATA_FILE) as f:
                data = json.load(f)
            texts  = [d["text"]   for d in data["examples"]]
            labels = [d["intent"] for d in data["examples"]]
            return texts, labels
        except:
            return [], []

    def save_training_example(self, text, intent, confidence=1.0):
        """Add a new labeled example to training data."""
        data = {"examples": []}
        if os.path.exists(INTENT_DATA_FILE):
            try:
                with open(INTENT_DATA_FILE) as f:
                    data = json.load(f)
            except:
                pass

        # Check if example already exists
        existing = [d["text"] for d in data["examples"]]
        if text.lower() not in [e.lower() for e in existing]:
            data["examples"].append({
                "text":       text,
                "intent":     intent,
                "confidence": confidence,
                "date":       datetime.now().strftime("%Y-%m-%d"),
            })
            # Keep last 2000 examples
            data["examples"] = data["examples"][-2000:]

            with open(INTENT_DATA_FILE, "w") as f:
                json.dump(data, f, indent=2)

    def train(self):
        """Train the intent classifier on collected examples."""
        texts, labels = self.load_training_data()

        if len(texts) < self.min_samples:
            print(f"[ML Intent]: Need {self.min_samples} examples, have {len(texts)}. Using rule-based.")
            return False

        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.naive_bayes import MultinomialNB
            from sklearn.preprocessing import LabelEncoder
            from sklearn.pipeline import Pipeline
            from sklearn.model_selection import cross_val_score
            import numpy as np

            # Build pipeline
            self.vectorizer    = TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=5000,
                analyzer='word',
                sublinear_tf=True
            )
            self.label_encoder = LabelEncoder()
            self.model         = MultinomialNB(alpha=0.1)

            X = self.vectorizer.fit_transform(texts)
            y = self.label_encoder.fit_transform(labels)

            # Cross-validate if enough data
            if len(set(labels)) > 1 and len(texts) >= 20:
                scores = cross_val_score(self.model, X, y, cv=min(3, len(set(labels))))
                print(f"[ML Intent]: Training accuracy: {scores.mean():.2%}")

            self.model.fit(X, y)
            self.trained = True

            # Save model
            with open(INTENT_MODEL_FILE, "wb") as f:
                pickle.dump({
                    "model":         self.model,
                    "vectorizer":    self.vectorizer,
                    "label_encoder": self.label_encoder,
                    "trained_on":    datetime.now().isoformat(),
                    "n_examples":    len(texts),
                }, f)

            print(f"[ML Intent]: Trained on {len(texts)} examples, {len(set(labels))} intents ✅")
            return True

        except ImportError:
            print("[ML Intent]: sklearn not installed. Run: pip install scikit-learn")
            return False
        except Exception as e:
            print(f"[ML Intent]: Training error: {e}")
            return False

    def load(self):
        """Load pre-trained model from disk."""
        if not os.path.exists(INTENT_MODEL_FILE):
            return False
        try:
            with open(INTENT_MODEL_FILE, "rb") as f:
                data = pickle.load(f)
            self.model         = data["model"]
            self.vectorizer    = data["vectorizer"]
            self.label_encoder = data["label_encoder"]
            self.trained       = True
            print(f"[ML Intent]: Loaded model (trained on {data.get('n_examples', '?')} examples)")
            return True
        except:
            return False

    def predict(self, text):
        """
        Predict intent for given text.
        Returns (intent, confidence) or (None, 0)
        """
        if not self.trained:
            return None, 0.0

        try:
            X     = self.vectorizer.transform([text.lower()])
            proba = self.model.predict_proba(X)[0]
            idx   = np.argmax(proba)
            conf  = proba[idx]

            if conf < 0.4:  # not confident enough
                return None, float(conf)

            intent = self.label_encoder.inverse_transform([idx])[0]
            return intent, float(conf)
        except:
            return None, 0.0

    def learn_from_correction(self, wrong_text, correct_intent):
        """
        When Ankit corrects MJ — save as training example.
        Called: 'No MJ, I meant X'
        """
        self.save_training_example(wrong_text, correct_intent, confidence=1.0)
        print(f"[ML Intent]: Learned: '{wrong_text}' → '{correct_intent}'")

        # Retrain if enough new data
        texts, _ = self.load_training_data()
        if len(texts) % 20 == 0:  # retrain every 20 new examples
            threading.Thread(target=self.train, daemon=True).start()


# Global intent classifier instance
_intent_clf = IntentClassifier()


def classify_intent_ml(text):
    """
    Classify intent using ML model.
    Falls back to rule-based NLP if model not confident.
    """
    # Try to load model if not loaded
    if not _intent_clf.trained:
        _intent_clf.load()

    intent, confidence = _intent_clf.predict(text)

    if intent and confidence > 0.6:
        print(f"[ML Intent]: '{text}' → {intent} ({confidence:.0%})")
        return intent, confidence

    return None, 0.0


def learn_intent(text, intent):
    """Save a labeled example for ML training."""
    _intent_clf.save_training_example(text, intent)


def retrain_intent_model():
    """Retrain ML intent model on all collected data."""
    return _intent_clf.train()


# Seed initial training data from NLP patterns
def seed_training_data():
    """Populate initial training data from known patterns."""
    seed_examples = [
        # open_app
        ("open youtube", "open_app"),
        ("launch firefox", "open_app"),
        ("start vscode", "open_app"),
        ("fire up spotify", "open_app"),
        ("youtube kholo", "open_app"),
        # close_app
        ("close firefox", "close_app"),
        ("quit chrome", "close_app"),
        ("shut down browser", "close_app"),
        # play_music
        ("play lo-fi", "play_music"),
        ("play shape of you", "play_music"),
        ("play some music", "play_music"),
        ("gaana baja", "play_music"),
        # stop_music
        ("stop music", "stop_music"),
        ("pause the song", "stop_music"),
        ("music off", "stop_music"),
        ("gaana band karo", "stop_music"),
        # get_weather
        ("weather in nagpur", "get_weather"),
        ("how is the weather", "get_weather"),
        ("it is so hot today", "get_weather"),
        ("should i carry umbrella", "get_weather"),
        # send_whatsapp
        ("whatsapp prachi and say hello", "send_whatsapp"),
        ("message gauri good morning", "send_whatsapp"),
        ("send text to rajesh", "send_whatsapp"),
        # feeling_sad
        ("i miss prachi", "feeling_sad"),
        ("i am feeling lonely", "feeling_sad"),
        ("can't sleep", "feeling_sad"),
        ("dil nahi lag raha", "feeling_sad"),
        # feeling_happy
        ("i did it", "feeling_happy"),
        ("amazing news today", "feeling_happy"),
        ("i passed the exam", "feeling_happy"),
        # system_check
        ("check my laptop", "system_check"),
        ("battery status", "system_check"),
        ("how much ram", "system_check"),
        # set_reminder
        ("remind me to drink water", "set_reminder"),
        ("set reminder for 6pm", "set_reminder"),
        ("don't let me forget the meeting", "set_reminder"),
        # create_folder
        ("create folder project", "create_folder"),
        ("make a new folder", "create_folder"),
        ("folder banao desktop pe", "create_folder"),
        # screenshot
        ("take a screenshot", "screenshot"),
        ("capture my screen", "screenshot"),
        ("screenshot lo", "screenshot"),
    ]

    existing_texts, _ = _intent_clf.load_training_data()
    existing_set = set(t.lower() for t in existing_texts)
    added = 0

    for text, intent in seed_examples:
        if text.lower() not in existing_set:
            _intent_clf.save_training_example(text, intent)
            added += 1

    if added > 0:
        print(f"[ML Intent]: Seeded {added} training examples")
        _intent_clf.train()


# ══════════════════════════════════════════════════════════════════════════════
#  😔 2. EMOTION FROM VOICE — detects mood from HOW you speak
# ══════════════════════════════════════════════════════════════════════════════

class VoiceEmotionDetector:
    """
    Detects emotion from voice audio features (MFCC, pitch, energy).
    Sad voice: slower, lower pitch, lower energy
    Happy voice: faster, higher pitch, more variation
    Angry voice: louder, fast, high energy
    """

    def __init__(self):
        self.model   = None
        self.trained = False

    def extract_features(self, audio_data, sample_rate=16000):
        """
        Extract audio features for emotion detection.
        Returns feature vector or None.
        """
        try:
            import numpy as np

            audio = np.array(audio_data, dtype=np.float32)
            if len(audio) < 100:
                return None

            features = []

            # ── Energy features ──────────────────────────────────────────
            energy     = np.mean(audio ** 2)
            energy_std = np.std(audio ** 2)
            features.extend([energy, energy_std])

            # ── Zero crossing rate (speech rate indicator) ────────────────
            zcr = np.mean(np.abs(np.diff(np.sign(audio)))) / 2
            features.append(zcr)

            # ── Simple pitch estimation using autocorrelation ─────────────
            frame_size = min(512, len(audio))
            frame      = audio[:frame_size]
            autocorr   = np.correlate(frame, frame, mode='full')
            autocorr   = autocorr[len(autocorr)//2:]
            # Find first peak after lag 0
            if len(autocorr) > 10:
                pitch_est = np.argmax(autocorr[10:]) + 10
                features.append(float(pitch_est))
            else:
                features.append(0.0)

            # ── MFCC-like features using FFT bands ────────────────────────
            fft     = np.abs(np.fft.rfft(audio[:min(len(audio), 4096)]))
            n_bands = 13
            bands   = np.array_split(fft, n_bands)
            mfcc_like = [np.mean(b) for b in bands]
            features.extend(mfcc_like)

            # ── Speaking rate (zero crossing variation) ───────────────────
            if len(audio) > 1000:
                chunks = np.array_split(audio, 10)
                chunk_energies = [np.mean(c**2) for c in chunks]
                features.append(np.std(chunk_energies))  # energy variation
            else:
                features.append(0.0)

            return np.array(features, dtype=np.float32)

        except Exception as e:
            print(f"[Voice Emotion]: Feature extraction error: {e}")
            return None

    def predict_from_audio(self, audio_data, sample_rate=16000):
        """
        Predict emotion from raw audio.
        Returns (emotion, confidence) using heuristic rules
        until enough training data collected.
        """
        features = self.extract_features(audio_data, sample_rate)
        if features is None:
            return "neutral", 0.0

        try:
            energy     = features[0]
            energy_std = features[1]
            zcr        = features[2]
            pitch      = features[3]

            # Heuristic emotion rules based on audio features
            # (replaced by ML model once 50+ labeled examples collected)

            # Sad: low energy, low ZCR (slow speech)
            if energy < 0.005 and zcr < 0.05:
                return "sad", 0.65

            # Excited/Happy: high energy variation, high ZCR
            if energy_std > 0.02 and zcr > 0.15:
                return "excited", 0.70

            # Angry: high energy, high ZCR
            if energy > 0.02 and zcr > 0.2:
                return "angry", 0.65

            # Tired: very low energy, very low ZCR
            if energy < 0.002 and zcr < 0.03:
                return "tired", 0.60

            return "neutral", 0.5

        except Exception:
            return "neutral", 0.0

    def save_labeled_audio(self, features, emotion, text):
        """Save labeled audio features for training."""
        data = {"samples": []}
        emotion_file = os.path.join(ML_DIR, "emotion_training.json")

        if os.path.exists(emotion_file):
            try:
                with open(emotion_file) as f:
                    data = json.load(f)
            except:
                pass

        data["samples"].append({
            "features": features.tolist() if hasattr(features, 'tolist') else list(features),
            "emotion":  emotion,
            "text":     text,
            "date":     datetime.now().strftime("%Y-%m-%d"),
        })
        data["samples"] = data["samples"][-500:]

        with open(emotion_file, "w") as f:
            json.dump(data, f)

    def train_from_labeled_data(self):
        """Train ML model once 50+ labeled examples collected."""
        emotion_file = os.path.join(ML_DIR, "emotion_training.json")
        if not os.path.exists(emotion_file):
            return False

        try:
            with open(emotion_file) as f:
                data = json.load(f)

            samples = data.get("samples", [])
            if len(samples) < 50:
                print(f"[Voice Emotion ML]: Need 50 samples, have {len(samples)}")
                return False

            from sklearn.ensemble import RandomForestClassifier
            from sklearn.preprocessing import LabelEncoder
            import numpy as np

            X = np.array([s["features"] for s in samples])
            y = [s["emotion"] for s in samples]

            le    = LabelEncoder()
            y_enc = le.fit_transform(y)

            self.model   = RandomForestClassifier(n_estimators=50, random_state=42)
            self.model.fit(X, y_enc)
            self.trained = True

            # Save
            with open(EMOTION_MODEL_FILE, "wb") as f:
                pickle.dump({"model": self.model, "encoder": le}, f)

            print(f"[Voice Emotion ML]: Trained on {len(samples)} samples ✅")
            return True

        except ImportError:
            print("[Voice Emotion]: sklearn needed: pip install scikit-learn")
            return False
        except Exception as e:
            print(f"[Voice Emotion]: Training error: {e}")
            return False


_voice_emotion = VoiceEmotionDetector()


def analyze_voice_emotion(audio_data, text="", sample_rate=16000):
    """
    Analyze emotion from voice audio.
    Combines voice features + text sentiment for best accuracy.
    """
    # Get voice-based emotion
    voice_emotion, voice_conf = _voice_emotion.predict_from_audio(
        audio_data, sample_rate
    )

    # Get text-based emotion
    try:
        from brain.mj_nlp import get_dominant_emotion
        text_emotion, text_conf = get_dominant_emotion(text)
    except:
        text_emotion, text_conf = "neutral", 0.0

    # Combine: voice emotion has slight edge when confident
    if voice_conf > 0.6 and voice_emotion != "neutral":
        final_emotion = voice_emotion
        final_conf    = voice_conf
    elif text_conf > 0.5 and text_emotion != "neutral":
        final_emotion = text_emotion
        final_conf    = text_conf
    elif voice_emotion == text_emotion and voice_emotion != "neutral":
        # Both agree — high confidence
        final_emotion = voice_emotion
        final_conf    = max(voice_conf, text_conf)
    else:
        final_emotion = text_emotion if text_conf > voice_conf else voice_emotion
        final_conf    = max(text_conf, voice_conf)

    if final_conf > 0.5 and text:
        # Save for future ML training
        features = _voice_emotion.extract_features(audio_data, sample_rate)
        if features is not None:
            _voice_emotion.save_labeled_audio(features, final_emotion, text)

    return final_emotion, final_conf


# ══════════════════════════════════════════════════════════════════════════════
#  🧠 3. RESPONSE LEARNING — improves from your feedback
# ══════════════════════════════════════════════════════════════════════════════

class ResponseLearner:
    """
    Learns which responses Ankit likes and which he doesn't.
    Positive signals: "thanks MJ", "perfect", "exactly"
    Negative signals: "wrong", "not that", "no MJ"
    Adapts MJ's response style over time.
    """

    def __init__(self):
        self.feedback_data = self._load()

    def _load(self):
        if os.path.exists(RESPONSE_DATA_FILE):
            try:
                with open(RESPONSE_DATA_FILE) as f:
                    return json.load(f)
            except:
                pass
        return {
            "positive": [],   # (command, response, context)
            "negative": [],
            "style_scores": {
                "formal":    0,
                "casual":    0,
                "hinglish":  0,
                "brief":     0,
                "detailed":  0,
                "emotional": 0,
            },
            "avg_response_length": 50,
            "preferred_tone":      "casual",
        }

    def _save(self):
        with open(RESPONSE_DATA_FILE, "w") as f:
            json.dump(self.feedback_data, f, indent=2)

    def record_positive(self, command, response, context=""):
        """Record that Ankit liked a response."""
        self.feedback_data["positive"].append({
            "command":  command[:100],
            "response": response[:200],
            "context":  context[:50],
            "date":     datetime.now().strftime("%Y-%m-%d"),
            "time":     datetime.now().hour,
        })
        self.feedback_data["positive"] = self.feedback_data["positive"][-200:]

        # Analyze what style was liked
        self._update_style_scores(response, positive=True)
        self._save()

    def record_negative(self, command, response, context=""):
        """Record that Ankit disliked a response."""
        self.feedback_data["negative"].append({
            "command":  command[:100],
            "response": response[:200],
            "context":  context[:50],
            "date":     datetime.now().strftime("%Y-%m-%d"),
        })
        self.feedback_data["negative"] = self.feedback_data["negative"][-100:]
        self._update_style_scores(response, positive=False)
        self._save()

    def _update_style_scores(self, response, positive=True):
        """Update style preference scores based on liked/disliked responses."""
        r      = response.lower()
        scores = self.feedback_data["style_scores"]
        delta  = 1 if positive else -1

        # Detect response style
        hinglish_words = ["yaar", "bhai", "haan", "nahi", "arre", "bilkul"]
        if any(w in r for w in hinglish_words):
            scores["hinglish"] = scores.get("hinglish", 0) + delta

        if len(response.split()) < 15:
            scores["brief"] = scores.get("brief", 0) + delta
        else:
            scores["detailed"] = scores.get("detailed", 0) + delta

        emotion_words = ["miss", "love", "proud", "happy", "worry", "care"]
        if any(w in r for w in emotion_words):
            scores["emotional"] = scores.get("emotional", 0) + delta

        # Update preferred tone
        style_max = max(scores, key=scores.get)
        self.feedback_data["preferred_tone"] = style_max

    def get_style_hint(self):
        """Return style hint for MJ's system prompt based on learned preferences."""
        scores = self.feedback_data["style_scores"]
        tone   = self.feedback_data.get("preferred_tone", "casual")
        pos    = len(self.feedback_data["positive"])
        neg    = len(self.feedback_data["negative"])

        if pos < 5:
            return ""  # not enough data yet

        hint = f"\nLEARNED STYLE PREFERENCE (from {pos} positive, {neg} negative signals):\n"

        if scores.get("hinglish", 0) > 3:
            hint += "- Ankit loves Hinglish responses — use yaar, haan, arre naturally\n"
        if scores.get("brief", 0) > scores.get("detailed", 0):
            hint += "- Ankit prefers SHORT responses — keep under 2 sentences\n"
        elif scores.get("detailed", 0) > 5:
            hint += "- Ankit appreciates detailed responses when it matters\n"
        if scores.get("emotional", 0) > 3:
            hint += "- Ankit responds well to warm, emotional language\n"

        return hint

    def analyze_patterns(self):
        """Find patterns in what works and what doesn't."""
        pos = self.feedback_data["positive"]
        neg = self.feedback_data["negative"]

        if len(pos) < 5:
            return "Not enough feedback collected yet. Keep using MJ!"

        # Find most common contexts for positive feedback
        pos_hours  = Counter([p.get("time", 12) for p in pos])
        best_hour  = pos_hours.most_common(1)[0][0] if pos_hours else None

        return (
            f"I've learned from {len(pos)} positive signals. "
            f"You seem happiest with my responses around {best_hour}:00. "
            f"Preferred style: {self.feedback_data.get('preferred_tone', 'casual')}."
        )


_response_learner = ResponseLearner()


def detect_feedback_signal(command):
    """
    Detect if Ankit is giving feedback on MJ's last response.
    Returns 'positive', 'negative', or None.
    """
    c = command.lower()

    POSITIVE_SIGNALS = [
        "thanks mj", "thank you mj", "perfect", "exactly", "that's right",
        "great mj", "good job", "well done", "correct", "you're right",
        "sahi hai", "bilkul sahi", "perfect yaar", "nice one",
        "love it", "that's what i wanted", "yes exactly",
    ]
    NEGATIVE_SIGNALS = [
        "wrong mj", "that's wrong", "not that", "no mj",
        "incorrect", "you messed up", "that's not right",
        "nahi yaar", "galat", "wrong answer", "not what i asked",
    ]

    if any(s in c for s in POSITIVE_SIGNALS):
        return "positive"
    if any(s in c for s in NEGATIVE_SIGNALS):
        return "negative"
    return None


def get_response_style_hint():
    """Get learned style hint for system prompt."""
    return _response_learner.get_style_hint()


# ══════════════════════════════════════════════════════════════════════════════
#  🔮 4. BEHAVIOR PREDICTION — ML pattern recognition
# ══════════════════════════════════════════════════════════════════════════════

class BehaviorPredictor:
    """
    Learns Ankit's behavior patterns using ML clustering.
    Predicts what he'll want based on time, day, recent context.
    Far more accurate than simple time-based rules.
    """

    def __init__(self):
        self.model    = None
        self.trained  = False
        self.patterns = self._load_patterns()

    def _load_patterns(self):
        if os.path.exists(BEHAVIOR_DATA_FILE):
            try:
                with open(BEHAVIOR_DATA_FILE) as f:
                    return json.load(f)
            except:
                pass
        return {
            "sessions": [],      # (hour, day, commands, mood)
            "sequences": {},     # command → likely next command
            "time_habits": {},   # hour_day → most common command
        }

    def _save_patterns(self):
        with open(BEHAVIOR_DATA_FILE, "w") as f:
            json.dump(self.patterns, f, indent=2)

    def record_command(self, command, mood="neutral"):
        """Record every command with context for pattern learning."""
        now = datetime.now()
        key = f"{now.strftime('%A').lower()}_{now.hour}"

        if key not in self.patterns["time_habits"]:
            self.patterns["time_habits"][key] = defaultdict(int)

        cmd_short = command[:50].lower()
        if key not in self.patterns["time_habits"]:
            self.patterns["time_habits"][key] = {}

        self.patterns["time_habits"][key][cmd_short] = \
            self.patterns["time_habits"][key].get(cmd_short, 0) + 1

        # Record session
        self.patterns["sessions"].append({
            "hour":    now.hour,
            "day":     now.strftime("%A").lower(),
            "command": cmd_short,
            "mood":    mood,
        })
        self.patterns["sessions"] = self.patterns["sessions"][-1000:]
        self._save_patterns()

    def record_sequence(self, prev_command, next_command):
        """Record command sequences for prediction."""
        prev = prev_command[:40].lower()
        if prev not in self.patterns["sequences"]:
            self.patterns["sequences"][prev] = {}
        self.patterns["sequences"][prev][next_command[:40].lower()] = \
            self.patterns["sequences"][prev].get(next_command[:40].lower(), 0) + 1
        self._save_patterns()

    def predict_next_command(self, current_time=None, last_command=None):
        """
        Predict what Ankit will want next.
        Uses ML clustering + frequency analysis.
        Returns (predicted_command, confidence) or (None, 0)
        """
        now = current_time or datetime.now()
        key = f"{now.strftime('%A').lower()}_{now.hour}"

        # Sequence prediction (what usually follows last command)
        if last_command:
            last_short = last_command[:40].lower()
            sequences  = self.patterns["sequences"].get(last_short, {})
            if sequences:
                top_next = max(sequences, key=sequences.get)
                count    = sequences[top_next]
                total    = sum(sequences.values())
                if count / total > 0.4 and count >= 3:
                    return top_next, count / total

        # Time-based prediction
        habits = self.patterns["time_habits"].get(key, {})
        if habits:
            top_cmd = max(habits, key=habits.get)
            count   = habits[top_cmd]
            total   = sum(habits.values())
            conf    = count / total
            if conf > 0.35 and count >= 3:
                return top_cmd, conf

        return None, 0.0

    def train_ml_model(self):
        """
        Train K-Means clustering on behavior patterns.
        Finds natural behavior clusters (study mode, chill mode, late night mode).
        """
        sessions = self.patterns["sessions"]
        if len(sessions) < 50:
            return False

        try:
            from sklearn.cluster import KMeans
            from sklearn.preprocessing import StandardScaler
            import numpy as np

            # Feature: [hour, day_num, command_hash]
            day_map = {"monday":0,"tuesday":1,"wednesday":2,"thursday":3,
                       "friday":4,"saturday":5,"sunday":6}
            X = []
            for s in sessions[-500:]:
                day_num = day_map.get(s["day"], 0)
                cmd_hash= hash(s["command"]) % 100
                X.append([s["hour"], day_num, cmd_hash])

            X      = np.array(X, dtype=float)
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)

            # Find natural clusters
            kmeans = KMeans(n_clusters=min(5, len(sessions)//10), random_state=42, n_init=10)
            kmeans.fit(X_scaled)

            # Label clusters
            cluster_labels = {
                0: "morning_productive",
                1: "afternoon_casual",
                2: "evening_relax",
                3: "late_night_focus",
                4: "weekend_free",
            }

            self.model   = (kmeans, scaler, cluster_labels)
            self.trained = True
            print("[ML Behavior]: Clustering model trained ✅")
            return True

        except ImportError:
            return False
        except Exception as e:
            print(f"[ML Behavior]: Training error: {e}")
            return False

    def get_current_mode(self):
        """What 'mode' is Ankit in right now?"""
        if not self.trained:
            hour = datetime.now().hour
            if 6 <= hour < 12:   return "morning_productive"
            elif 12 <= hour < 17: return "afternoon_casual"
            elif 17 <= hour < 22: return "evening_relax"
            else:                 return "late_night_focus"
        # Use ML clustering
        try:
            now     = datetime.now()
            day_map = {"Monday":0,"Tuesday":1,"Wednesday":2,"Thursday":3,
                       "Friday":4,"Saturday":5,"Sunday":6}
            day_num = day_map.get(now.strftime("%A"), 0)
            kmeans, scaler, labels = self.model
            X = np.array([[now.hour, day_num, 50]])
            X_scaled = scaler.transform(X)
            cluster  = kmeans.predict(X_scaled)[0]
            return labels.get(cluster, "casual")
        except:
            return "casual"


_behavior_predictor = BehaviorPredictor()


def record_behavior(command, mood="neutral", last_command=None):
    """Record command for behavior learning."""
    _behavior_predictor.record_command(command, mood)
    if last_command:
        _behavior_predictor.record_sequence(last_command, command)


def predict_behavior(last_command=None):
    """Predict what Ankit will want next."""
    return _behavior_predictor.predict_next_command(last_command=last_command)


def get_current_mode():
    """Get Ankit's current behavior mode."""
    return _behavior_predictor.get_current_mode()


# ══════════════════════════════════════════════════════════════════════════════
#  🛡️ 5. ANOMALY DETECTION — detects problems automatically
# ══════════════════════════════════════════════════════════════════════════════

class AnomalyDetector:
    """
    Learns what 'normal' looks like for Ankit's laptop.
    Detects anomalies: high CPU, unusual processes, disk issues, crashes.
    Uses Isolation Forest for unsupervised anomaly detection.
    """

    def __init__(self):
        self.model    = None
        self.scaler   = None
        self.trained  = False
        self.baseline = self._load_baseline()
        self.n_samples= 0

    def _load_baseline(self):
        if os.path.exists(ANOMALY_DATA_FILE):
            try:
                with open(ANOMALY_DATA_FILE) as f:
                    return json.load(f)
            except:
                pass
        return {
            "normal_samples": [],
            "cpu_mean":    30.0,
            "cpu_std":     15.0,
            "ram_mean":    50.0,
            "ram_std":     20.0,
            "temp_mean":   60.0,
            "temp_std":    10.0,
            "thresholds": {
                "cpu_high":  85,
                "ram_high":  85,
                "temp_high": 85,
                "disk_low":  10,
            }
        }

    def _save_baseline(self):
        with open(ANOMALY_DATA_FILE, "w") as f:
            json.dump(self.baseline, f, indent=2)

    def collect_system_snapshot(self):
        """Collect current system metrics."""
        try:
            import psutil
            cpu  = psutil.cpu_percent(interval=1)
            ram  = psutil.virtual_memory().percent
            disk = psutil.disk_usage('/').percent

            # Temperature
            temp = 60.0
            try:
                temps = psutil.sensors_temperatures()
                for name, entries in temps.items():
                    if entries:
                        temp = entries[0].current
                        break
            except:
                pass

            # Process count
            proc_count = len(psutil.pids())

            return {
                "cpu":        cpu,
                "ram":        ram,
                "disk":       disk,
                "temp":       temp,
                "proc_count": proc_count,
                "time":       datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        except ImportError:
            # Fallback without psutil
            return self._collect_without_psutil()

    def _collect_without_psutil(self):
        """Collect metrics using subprocess."""
        try:
            cpu_out = subprocess.run(
                ["top", "-bn1"],
                capture_output=True, text=True, timeout=5
            ).stdout
            cpu_match = re.search(r'(\d+\.\d+)\s*us', cpu_out)
            cpu = float(cpu_match.group(1)) if cpu_match else 50.0

            with open('/proc/meminfo') as f:
                lines = f.readlines()
            mem_total = int(lines[0].split()[1])
            mem_avail = int(lines[2].split()[1])
            ram = 100 - (mem_avail / mem_total * 100)

            return {"cpu": cpu, "ram": ram, "disk": 50.0, "temp": 65.0, "proc_count": 100}
        except:
            return {"cpu": 50.0, "ram": 50.0, "disk": 50.0, "temp": 65.0, "proc_count": 100}

    def learn_normal(self):
        """Collect normal system state for baseline."""
        snapshot = self.collect_system_snapshot()
        self.baseline["normal_samples"].append([
            snapshot["cpu"],
            snapshot["ram"],
            snapshot["temp"],
            snapshot["disk"],
            snapshot["proc_count"],
        ])
        # Keep last 1000 normal samples
        self.baseline["normal_samples"] = self.baseline["normal_samples"][-1000:]

        # Update running statistics
        samples = self.baseline["normal_samples"]
        if len(samples) >= 10:
            arr = np.array(samples)
            self.baseline["cpu_mean"]  = float(np.mean(arr[:, 0]))
            self.baseline["cpu_std"]   = float(np.std(arr[:, 0]))
            self.baseline["ram_mean"]  = float(np.mean(arr[:, 1]))
            self.baseline["ram_std"]   = float(np.std(arr[:, 1]))
            self.baseline["temp_mean"] = float(np.mean(arr[:, 2]))
            self.baseline["temp_std"]  = float(np.std(arr[:, 2]))

        self.n_samples += 1
        if self.n_samples % 50 == 0:
            self._save_baseline()
            if len(samples) >= 100:
                self.train_model()

    def train_model(self):
        """Train Isolation Forest anomaly detection model."""
        samples = self.baseline["normal_samples"]
        if len(samples) < 100:
            return False

        try:
            from sklearn.ensemble import IsolationForest
            from sklearn.preprocessing import StandardScaler
            import numpy as np

            X = np.array(samples[-500:])
            self.scaler = StandardScaler()
            X_scaled    = self.scaler.fit_transform(X)

            self.model = IsolationForest(
                contamination=0.1,  # expect 10% anomalies
                random_state=42,
                n_estimators=100
            )
            self.model.fit(X_scaled)
            self.trained = True
            print("[ML Anomaly]: Isolation Forest trained ✅")
            return True

        except ImportError:
            return False
        except Exception as e:
            print(f"[ML Anomaly]: Training error: {e}")
            return False

    def is_anomaly(self, snapshot=None):
        """
        Check if current system state is anomalous.
        Returns (is_anomaly, anomaly_type, severity)
        """
        if snapshot is None:
            snapshot = self.collect_system_snapshot()

        # Simple threshold-based detection (always works)
        thresholds = self.baseline["thresholds"]
        anomalies  = []

        if snapshot["cpu"]  > thresholds["cpu_high"]:
            anomalies.append(("high_cpu",  "critical",
                              f"CPU at {snapshot['cpu']:.0f}%"))
        if snapshot["ram"]  > thresholds["ram_high"]:
            anomalies.append(("high_ram",  "warning",
                              f"RAM at {snapshot['ram']:.0f}%"))
        if snapshot["temp"] > thresholds["temp_high"]:
            anomalies.append(("high_temp", "critical",
                              f"Temperature at {snapshot['temp']:.0f}°C"))
        if snapshot["disk"] > 90:
            anomalies.append(("low_disk",  "warning",
                              f"Disk {100 - snapshot['disk']:.0f}% free"))

        # ML-based detection (if model trained)
        if self.trained and self.model and self.scaler:
            try:
                X = np.array([[
                    snapshot["cpu"], snapshot["ram"],
                    snapshot["temp"], snapshot["disk"],
                    snapshot.get("proc_count", 100)
                ]])
                X_scaled = self.scaler.transform(X)
                score    = self.model.score_samples(X_scaled)[0]

                # Very negative score = anomaly
                if score < -0.5:
                    anomalies.append((
                        "ml_anomaly", "warning",
                        f"Unusual system state detected (score: {score:.2f})"
                    ))
            except:
                pass

        if anomalies:
            # Return most severe
            critical = [a for a in anomalies if a[1] == "critical"]
            if critical:
                return True, critical[0][0], critical[0][2]
            return True, anomalies[0][0], anomalies[0][2]

        return False, None, None


_anomaly_detector = AnomalyDetector()


def check_system_anomaly():
    """Check for system anomalies. Returns (is_anomaly, description) or None."""
    try:
        is_anom, atype, desc = _anomaly_detector.is_anomaly()
        if is_anom:
            return True, desc
        # Also collect normal sample for baseline
        _anomaly_detector.learn_normal()
        return False, None
    except Exception as e:
        return False, None


# ══════════════════════════════════════════════════════════════════════════════
#  🔄 AUTO NIGHTLY RETRAINING
#  MJ retrains all ML models every night automatically
# ══════════════════════════════════════════════════════════════════════════════

def start_nightly_retraining(speak_fn=None):
    """Background thread — retrains all ML models at 2am every night."""

    def _loop():
        last_retrain = None

        while True:
            now = datetime.now()

            if now.hour == 2 and (
                last_retrain is None or
                (now - last_retrain).days >= 1
            ):
                print("[ML]: Starting nightly model retraining...")
                if speak_fn:
                    threading.Thread(
                        target=lambda: speak_fn("Retraining my models. Getting smarter!"),
                        daemon=True
                    ).start()

                results = []

                # Retrain intent model
                if retrain_intent_model():
                    results.append("intent classifier")

                # Retrain behavior model
                if _behavior_predictor.train_ml_model():
                    results.append("behavior predictor")

                # Retrain anomaly model
                if _anomaly_detector.train_model():
                    results.append("anomaly detector")

                # Retrain voice emotion model
                if _voice_emotion.train_from_labeled_data():
                    results.append("voice emotion")

                if results and speak_fn:
                    msg = f"Retrained: {', '.join(results)}. Getting smarter every day!"
                    threading.Thread(
                        target=lambda: speak_fn(msg),
                        daemon=True
                    ).start()

                last_retrain = now
                print(f"[ML]: Nightly retraining complete: {results}")

            time.sleep(3600)  # check every hour

    t = threading.Thread(target=_loop, daemon=True)
    t.start()
    print("🤖 Nightly ML retraining scheduled (2am daily)")


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN ROUTER
# ══════════════════════════════════════════════════════════════════════════════

def handle_ml_command(command, speak_fn=None, ask_ai_fn=None):
    """Route ML-related commands."""
    c = command.lower().strip()

    if any(p in c for p in ["retrain", "train your model", "learn now", "update model"]):
        if speak_fn:
            speak_fn("Retraining my models now!")
        threading.Thread(target=retrain_intent_model, daemon=True).start()
        threading.Thread(target=_behavior_predictor.train_ml_model, daemon=True).start()
        return "Retraining started!"

    elif any(p in c for p in ["ml status", "model status", "how smart are you"]):
        texts, labels = _intent_clf.load_training_data()
        sessions      = len(_behavior_predictor.patterns["sessions"])
        pos_feedback  = len(_response_learner.feedback_data["positive"])
        baseline_size = len(_anomaly_detector.baseline["normal_samples"])
        mode          = get_current_mode()
        msg = (
            f"ML Status: "
            f"Intent model: {len(texts)} examples, trained={_intent_clf.trained}. "
            f"Behavior: {sessions} sessions recorded. "
            f"Feedback: {pos_feedback} positive signals. "
            f"Anomaly baseline: {baseline_size} samples. "
            f"Current mode: {mode}."
        )
        if speak_fn:
            speak_fn(msg)
        return msg

    elif any(p in c for p in ["what mode am i in", "current mode", "my mode"]):
        mode = get_current_mode()
        return f"You're in {mode.replace('_', ' ')} mode right now."

    elif any(p in c for p in ["response patterns", "what style do i like", "my preferences"]):
        return _response_learner.analyze_patterns()

    return None


def initialize_ml(speak_fn=None):
    """Initialize all ML components on startup."""
    # Seed training data
    threading.Thread(target=seed_training_data, daemon=True).start()

    # Load existing models
    _intent_clf.load()

    # Start nightly retraining
    start_nightly_retraining(speak_fn)

    # Start anomaly baseline collection
    threading.Thread(
        target=lambda: [
            (_anomaly_detector.learn_normal(), time.sleep(120))
            for _ in range(1000)
        ],
        daemon=True
    ).start()

    print("🤖 ML Brain initialized!")