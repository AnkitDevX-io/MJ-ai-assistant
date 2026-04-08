# commands/system_info.py
# MJ — Full Linux System Awareness Module
# Gives MJ complete read + control access to the laptop

import os
import subprocess
import shutil
import platform
from datetime import datetime, timedelta


# ══════════════════════════════════════════════════════════════════════════════
#  STORAGE & MEMORY
# ══════════════════════════════════════════════════════════════════════════════

def get_disk_space():
    """How much disk space is free / used / total."""
    total, used, free = shutil.disk_usage("/")
    total_gb = total / (1024 ** 3)
    used_gb  = used  / (1024 ** 3)
    free_gb  = free  / (1024 ** 3)
    percent_used = (used / total) * 100
    return (
        f"You have {free_gb:.1f} GB free out of {total_gb:.1f} GB total. "
        f"{used_gb:.1f} GB is used — that's {percent_used:.0f}% full."
    )


def get_ram_usage():
    """Current RAM usage."""
    try:
        import psutil
        ram = psutil.virtual_memory()
        total_gb = ram.total / (1024 ** 3)
        used_gb  = ram.used  / (1024 ** 3)
        free_gb  = ram.available / (1024 ** 3)
        percent  = ram.percent
        return (
            f"RAM: {used_gb:.1f} GB used out of {total_gb:.1f} GB total. "
            f"{free_gb:.1f} GB available. {percent}% in use."
        )
    except ImportError:
        # Fallback without psutil
        with open("/proc/meminfo") as f:
            lines = f.readlines()
        mem = {}
        for line in lines:
            parts = line.split()
            mem[parts[0].rstrip(":")] = int(parts[1])
        total_mb = mem["MemTotal"] // 1024
        free_mb  = (mem["MemAvailable"]) // 1024
        used_mb  = total_mb - free_mb
        return (
            f"RAM: {used_mb} MB used out of {total_mb} MB total. "
            f"{free_mb} MB available."
        )


def get_cpu_usage():
    """Current CPU usage percentage."""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=1)
        cores = psutil.cpu_count()
        freq = psutil.cpu_freq()
        freq_text = f" running at {freq.current:.0f} MHz" if freq else ""
        return f"CPU is at {cpu}% usage. You have {cores} cores{freq_text}."
    except ImportError:
        result = subprocess.run(
            ["top", "-bn1"],
            capture_output=True, text=True
        )
        for line in result.stdout.split("\n"):
            if "Cpu(s)" in line or "%Cpu" in line:
                return f"CPU info: {line.strip()}"
        return "Could not read CPU usage."


def get_battery_status():
    """Battery level and charging status."""
    try:
        import psutil
        battery = psutil.sensors_battery()
        if battery is None:
            return "No battery detected — you're probably on a desktop or fully plugged in."
        percent = battery.percent
        plugged = "charging" if battery.power_plugged else "on battery"
        if battery.power_plugged:
            return f"Battery is at {percent:.0f}% and currently charging."
        else:
            # Estimate time left
            secs_left = battery.secsleft
            if secs_left > 0:
                mins = secs_left // 60
                hrs  = mins // 60
                mins = mins % 60
                time_text = f"{hrs}h {mins}m remaining" if hrs > 0 else f"{mins} minutes remaining"
                return f"Battery is at {percent:.0f}% — {time_text}. Not plugged in."
            return f"Battery is at {percent:.0f}%. Not plugged in."
    except ImportError:
        # Read from /sys directly
        bat_path = "/sys/class/power_supply/BAT0"
        if not os.path.exists(bat_path):
            bat_path = "/sys/class/power_supply/BAT1"
        if os.path.exists(bat_path):
            try:
                capacity = open(f"{bat_path}/capacity").read().strip()
                status   = open(f"{bat_path}/status").read().strip()
                return f"Battery is at {capacity}%. Status: {status}."
            except:
                pass
        return "Could not read battery status."


# ══════════════════════════════════════════════════════════════════════════════
#  SYSTEM INFO
# ══════════════════════════════════════════════════════════════════════════════

def get_system_info():
    """General system overview."""
    uname = platform.uname()
    return (
        f"You're running {uname.system} {uname.release} "
        f"on a {uname.machine} machine. "
        f"Hostname is {uname.node}."
    )


def get_uptime():
    """How long the system has been running."""
    try:
        import psutil
        boot_time = psutil.boot_time()
        uptime_seconds = (datetime.now() - datetime.fromtimestamp(boot_time)).total_seconds()
        hours   = int(uptime_seconds // 3600)
        minutes = int((uptime_seconds % 3600) // 60)
        return f"Your laptop has been running for {hours} hours and {minutes} minutes."
    except ImportError:
        with open("/proc/uptime") as f:
            seconds = float(f.read().split()[0])
        hours   = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"Your laptop has been running for {hours} hours and {minutes} minutes."


def get_running_processes(top_n=5):
    """Top CPU-consuming processes."""
    try:
        import psutil
        procs = []
        for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            try:
                procs.append(p.info)
            except:
                pass
        # Sort by CPU
        procs = sorted(procs, key=lambda x: x['cpu_percent'] or 0, reverse=True)
        top = procs[:top_n]
        names = ", ".join([p['name'] for p in top if p['name']])
        return f"Top processes right now: {names}."
    except ImportError:
        result = subprocess.run(
            ["ps", "aux", "--sort=-%cpu"],
            capture_output=True, text=True
        )
        lines = result.stdout.strip().split("\n")[1:top_n+1]
        names = [l.split()[10].split("/")[-1] for l in lines if l]
        return f"Top processes: {', '.join(names)}."


def get_network_status():
    """Check if internet is connected and show IP."""
    try:
        import psutil
        # Check if any network interface is up
        stats = psutil.net_if_stats()
        active = [iface for iface, s in stats.items() if s.isup and iface != "lo"]

        # Try to get IP
        addrs = psutil.net_if_addrs()
        ips = []
        for iface in active:
            if iface in addrs:
                for addr in addrs[iface]:
                    if addr.family == 2:  # AF_INET = IPv4
                        ips.append(f"{iface}: {addr.address}")

        # Test actual connectivity
        ping = subprocess.run(
            ["ping", "-c", "1", "-W", "2", "8.8.8.8"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        connected = ping.returncode == 0
        status = "connected to the internet" if connected else "not connected to the internet"
        ip_text = f" Your IP: {', '.join(ips)}." if ips else ""
        return f"You are {status}.{ip_text}"
    except ImportError:
        ping = subprocess.run(
            ["ping", "-c", "1", "-W", "2", "8.8.8.8"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return "Internet is connected." if ping.returncode == 0 else "No internet connection."


def get_wifi_name():
    """Get current WiFi network name."""
    try:
        result = subprocess.run(
            ["iwgetid", "-r"],
            capture_output=True, text=True
        )
        ssid = result.stdout.strip()
        if ssid:
            return f"You are connected to WiFi network: {ssid}."
        return "Not connected to any WiFi network."
    except:
        return "Could not read WiFi info."


def get_temperature():
    """CPU temperature if available."""
    try:
        import psutil
        temps = psutil.sensors_temperatures()
        if not temps:
            return "Temperature sensors not available on this machine."
        for name, entries in temps.items():
            if entries:
                temp = entries[0].current
                return f"CPU temperature is {temp:.1f}°C."
        return "Could not read temperature."
    except:
        # Try reading directly
        temp_path = "/sys/class/thermal/thermal_zone0/temp"
        if os.path.exists(temp_path):
            with open(temp_path) as f:
                temp = int(f.read().strip()) / 1000
            return f"CPU temperature is {temp:.1f}°C."
        return "Temperature info not available."


def get_screen_brightness():
    """Get current screen brightness level."""
    try:
        result = subprocess.run(
            ["brightnessctl", "get"],
            capture_output=True, text=True
        )
        max_result = subprocess.run(
            ["brightnessctl", "max"],
            capture_output=True, text=True
        )
        if result.returncode == 0 and max_result.returncode == 0:
            current = int(result.stdout.strip())
            maximum = int(max_result.stdout.strip())
            percent = int((current / maximum) * 100)
            return f"Screen brightness is at {percent}%."
    except:
        pass
    return "Could not read brightness."


def set_screen_brightness(level):
    """Set screen brightness. Level = 0-100."""
    try:
        subprocess.run(
            ["brightnessctl", "set", f"{level}%"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return f"Brightness set to {level}%."
    except:
        return "Could not change brightness. Make sure brightnessctl is installed."


def get_volume_level():
    """Get current system volume level."""
    try:
        result = subprocess.run(
            ["amixer", "-D", "pulse", "get", "Master"],
            capture_output=True, text=True
        )
        import re
        match = re.search(r'\[(\d+)%\]', result.stdout)
        muted  = "[off]" in result.stdout
        if match:
            vol = match.group(1)
            status = "muted" if muted else f"at {vol}%"
            return f"Volume is {status}."
    except:
        pass
    return "Could not read volume level."


def list_files_in_folder(path=None):
    """List files in a folder."""
    if path is None:
        path = os.path.expanduser("~/Desktop")
    if not os.path.exists(path):
        return f"Folder not found: {path}"
    items = os.listdir(path)
    if not items:
        return f"The folder at {path} is empty."
    files   = [i for i in items if os.path.isfile(os.path.join(path, i))]
    folders = [i for i in items if os.path.isdir(os.path.join(path, i))]
    result = f"In {path}: "
    if folders:
        result += f"{len(folders)} folders ({', '.join(folders[:5])}{'...' if len(folders)>5 else ''}). "
    if files:
        result += f"{len(files)} files ({', '.join(files[:5])}{'...' if len(files)>5 else ''})."
    return result


def get_full_system_report():
    """Full system health report — disk, RAM, CPU, battery, network."""
    parts = [
        get_disk_space(),
        get_ram_usage(),
        get_cpu_usage(),
        get_battery_status(),
        get_network_status(),
    ]
    return " | ".join(parts)


# ══════════════════════════════════════════════════════════════════════════════
#  COMMAND ROUTER — called from execute_command in system_tasks.py
# ══════════════════════════════════════════════════════════════════════════════

def handle_system_info_command(command):
    """
    Route system info voice commands to the right function.
    Returns a string response or None if not a system info command.
    """
    c = command.lower().strip()

    # ── Storage / Disk ────────────────────────────────────────────────────────
    if any(p in c for p in [
        "disk space", "storage space", "how much space",
        "memory space", "free space", "storage left",
        "how much memory", "how much storage", "remaining space",
        "space left", "storage remaining"
    ]):
        return get_disk_space()

    # ── RAM ───────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "ram", "ram usage", "memory usage", "how much ram",
        "memory status", "how much memory is used"
    ]):
        return get_ram_usage()

    # ── CPU ───────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "cpu", "processor", "cpu usage", "processor usage",
        "how much cpu", "cpu load"
    ]):
        return get_cpu_usage()

    # ── Battery ───────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "battery", "battery level", "battery status",
        "how much battery", "charge level", "battery percentage",
        "is it charging", "how long battery"
    ]):
        return get_battery_status()

    # ── Temperature ───────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "temperature", "cpu temperature", "how hot",
        "is it overheating", "temp"
    ]):
        return get_temperature()

    # ── Network / Internet ────────────────────────────────────────────────────
    elif any(p in c for p in [
        "internet", "network", "wifi status", "am i connected",
        "is internet working", "connection", "my ip", "ip address"
    ]):
        return get_network_status()

    # ── WiFi name ─────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "wifi name", "connected to wifi", "which wifi",
        "what wifi", "network name"
    ]):
        return get_wifi_name()

    # ── Uptime ────────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "uptime", "how long running", "how long laptop on",
        "how long has laptop been on", "system uptime"
    ]):
        return get_uptime()

    # ── Processes ─────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "running processes", "what's running", "what is running",
        "top processes", "background apps", "active processes"
    ]):
        return get_running_processes()

    # ── Volume level ──────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "volume level", "what's the volume", "current volume",
        "how loud", "volume status"
    ]):
        return get_volume_level()

    # ── Brightness ────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "brightness", "screen brightness", "how bright",
        "brightness level"
    ]):
        return get_screen_brightness()

    # ── Set brightness ────────────────────────────────────────────────────────
    elif "set brightness" in c or "brightness to" in c:
        import re
        match = re.search(r'(\d+)', c)
        if match:
            level = int(match.group(1))
            level = max(0, min(100, level))
            return set_screen_brightness(level)
        return "Please say a brightness level like 'set brightness to 70'"

    # ── List files ────────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "list files", "what files", "show files",
        "what's on desktop", "what is on desktop",
        "files on desktop", "show desktop files"
    ]):
        return list_files_in_folder()

    # ── System info ───────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "system info", "system information", "about this laptop",
        "what laptop", "os info", "operating system"
    ]):
        return get_system_info()

    # ── Full report ───────────────────────────────────────────────────────────
    elif any(p in c for p in [
        "system report", "full report", "system status",
        "how is my laptop", "laptop status", "health check",
        "check my laptop", "laptop health"
    ]):
        return get_full_system_report()

    return None  # Not a system info command