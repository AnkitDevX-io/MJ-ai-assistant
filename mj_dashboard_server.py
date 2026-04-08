# mj_dashboard_server.py
# Lightweight HTTP server that feeds real system data to MJ dashboard
# Run alongside main.py — provides live stats to the browser UI

import os
import re
import json
import time
import subprocess
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

HOME       = os.path.expanduser("~")
PORT       = 7860

# Shared state — updated by main.py hooks
_state = {
    "cpu":        0,
    "ram":        0,
    "gpu":        0,
    "disk":       0,
    "battery":    100,
    "temp":       60,
    "wifi":       "Connected",
    "net":        "Online",
    "speech":     "Hey Ankit! I'm here. 🤍",
    "emotion":    "happy",
    "mj_energy":  100,
    "sessions":   0,
    "memory_count": 0,
    "weather":    {"temp":"--","desc":"LOADING","icon":"🌤️","city":"Nagpur"},
    "night_mode": False,
    "mode":       "afternoon",
    "last_command": "",
    "reminders":  [],
    "goals":      [],
}


def update_state(**kwargs):
    """Called from main.py to update dashboard state."""
    _state.update(kwargs)


def collect_system_stats():
    """Collect real system stats every 5 seconds."""
    while True:
        try:
            # CPU
            cpu_out, _ = _run(["top", "-bn1"])
            m = re.search(r"(\d+\.\d+)\s*us", cpu_out)
            if m:
                _state["cpu"] = float(m.group(1))

            # RAM
            with open('/proc/meminfo') as f:
                lines = f.readlines()
            total = int(lines[0].split()[1])
            avail = int(lines[2].split()[1])
            _state["ram"] = round((1 - avail/total) * 100, 1)

            # Disk
            df_out, _ = _run(["df", "-h", "/"])
            lines = df_out.strip().split('\n')
            if len(lines) > 1:
                parts = lines[1].split()
                if len(parts) >= 5:
                    _state["disk"] = int(parts[4].replace('%',''))

            # Temperature
            try:
                temp_out, _ = _run(["cat", "/sys/class/thermal/thermal_zone0/temp"])
                if temp_out.strip().isdigit():
                    _state["temp"] = int(temp_out.strip()) / 1000
                else:
                    # Try sensors
                    sensors_out, _ = _run(["sensors"])
                    m = re.search(r'[\+\-](\d+\.\d+)°C', sensors_out)
                    if m:
                        _state["temp"] = float(m.group(1))
            except:
                pass

            # Battery
            try:
                bat_out, _ = _run(["cat", "/sys/class/power_supply/BAT0/capacity"])
                if bat_out.strip().isdigit():
                    _state["battery"] = int(bat_out.strip())
            except:
                pass

            # WiFi
            wifi_out, _ = _run(["iwgetid", "-r"])
            if wifi_out.strip():
                _state["wifi"] = wifi_out.strip()

            # Load reminders
            rem_file = os.path.join(HOME, ".mj_reminders.json")
            if os.path.exists(rem_file):
                with open(rem_file) as f:
                    rems = json.load(f)
                _state["reminders"] = [
                    {"text": r["text"], "time": r["trigger"][-8:-3]}
                    for r in rems
                    if not r.get("done") and "trigger" in r
                ][:5]

            # Load goals
            goals_file = os.path.join(HOME, ".mj_goals.json")
            if os.path.exists(goals_file):
                with open(goals_file) as f:
                    goals_data = json.load(f)
                today = datetime.now().strftime("%Y-%m-%d")
                _state["goals"] = [
                    {
                        "goal": g["goal"],
                        "done": g.get("last_done") == today,
                        "streak": g.get("streak", 0)
                    }
                    for g in goals_data.get("goals", [])
                    if g.get("active")
                ][:4]

            # Load memory count
            conv_dir = os.path.join(HOME, ".mj_conversations")
            if os.path.exists(conv_dir):
                count = 0
                for f in os.listdir(conv_dir):
                    if f.endswith('.json'):
                        try:
                            with open(os.path.join(conv_dir, f)) as fp:
                                count += len(json.load(fp))
                        except:
                            pass
                _state["memory_count"] = count

            # MJ personality state
            pers_file = os.path.join(HOME, ".mj_personality.json")
            if os.path.exists(pers_file):
                with open(pers_file) as f:
                    pers = json.load(f)
                _state["mj_energy"]  = pers.get("energy", 100)
                _state["emotion"]    = pers.get("mood", "happy")
                _state["sessions"]   = pers.get("total_sessions", 0)

        except Exception as e:
            pass

        time.sleep(5)


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        return r.stdout, r.returncode
    except:
        return "", -1


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/stats':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(_state).encode())

        elif self.path == '/':
            # Serve dashboard HTML
            dash_path = os.path.join(
                HOME, "Desktop", "ai_friend", "mj_dashboard.html"
            )
            if os.path.exists(dash_path):
                with open(dash_path, 'rb') as f:
                    content = f.read()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_response(404)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass  # silence access logs


def start_dashboard_server():
    """Start dashboard server in background thread."""
    # Start stats collector
    t1 = threading.Thread(target=collect_system_stats, daemon=True)
    t1.start()

    # Start HTTP server
    server = HTTPServer(('localhost', PORT), DashboardHandler)

    t2 = threading.Thread(target=server.serve_forever, daemon=True)
    t2.start()

    print(f"🖥️  MJ Dashboard: http://localhost:{PORT}")
    return server


# Hook for main.py to update speech
def update_speech(text):
    """Called every time MJ speaks — updates dashboard."""
    # Clean emojis for dashboard
    clean = re.sub(r'[^\x00-\x7F]+', '', text).strip()
    if clean:
        _state["speech"] = text[:80]


def update_emotion(emotion):
    _state["emotion"] = emotion


def update_last_command(command):
    _state["last_command"] = command[:50]