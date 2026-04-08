# utils/alsa_suppress.py

import os
import sys
import ctypes

def suppress_alsa():
    # Set environment variables
    os.environ["JACK_NO_AUDIO_RESERVATION"] = "1"
    os.environ["PYTHONWARNINGS"] = "ignore"

    # Suppress Python stderr
    sys.stderr = open(os.devnull, 'w')

    # Suppress C-level stderr (ALSA/JACK errors come from here)
    # This redirects the actual file descriptor, not just Python's wrapper
    try:
        libc = ctypes.CDLL(None)
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, 2)  # fd 2 = stderr
        os.close(devnull)
    except Exception:
        pass