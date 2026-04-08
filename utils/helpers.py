# utils/helpers.py

import datetime


def get_time():
    """Return current system time"""
    now = datetime.datetime.now()
    return now.strftime("%I:%M %p")


def get_date():
    """Return current system date"""
    today = datetime.date.today()
    return today.strftime("%B %d, %Y")


def clean_command(command):
    """Remove assistant name and filler words from command"""
    command = command.lower().strip()

    # Remove all variations of how user might call MJ
    filler = [
        "hey MJ", "ok MJ", "okay MJ", "MJ",
        "hey jarvis", "jarvis",   # keep old name too just in case
        "please", "can you", "could you", "i want to",
        "i want you to", "would you", "will you",
    ]

    for word in filler:
        command = command.replace(word, "").strip()

    return command


def get_greeting():
    """Return time-based greeting"""
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning"
    elif hour < 17:
        return "Good afternoon"
    else:
        return "Good evening"