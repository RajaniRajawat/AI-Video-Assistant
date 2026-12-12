"""
meetingbot.py - Google Meet bot (Windows)

Yeh script 3 kaam karti hai:
  1. Chromium kholkar Meet link par guest ki tarah join karti hai
  2. ffmpeg se meeting ki awaaz record karti hai (VB-Cable ke through)
  3. Meeting khatam hote hi recording ek .wav file mein save kar deti hai

Chalane ka tarika (audio_processor.py ise khud chalata hai):
    python utils/meetingbot.py <meet_link> <output.wav>

.env mein ye settings de sakte ho (sab optional):
    MEET_AUDIO_DEVICE=CABLE Output (VB-Audio Virtual Cable)
    MEET_BOT_NAME=AI Meeting Assistant
    MEET_MAX_MINUTES=60
"""

import os
import re
import sys
import time
import subprocess

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

load_dotenv()

AUDIO_DEVICE = os.getenv("MEET_AUDIO_DEVICE", "CABLE Output (VB-Audio Virtual Cable)")
BOT_NAME = os.getenv("MEET_BOT_NAME", "AI Meeting Assistant")
MAX_MINUTES = int(os.getenv("MEET_MAX_MINUTES", "60"))   # itni der baad bot khud nikal jayega
ADMIT_WAIT_SECONDS = 300                                 # host ke admit karne ka intezaar

# Meet mein "meeting ke andar ho" ka pata isi button se chalta hai
LEAVE_BUTTON = 'button[aria-label="Leave call"]'


# ─── 1. Recording (ffmpeg) ──────────────────────────────────────────────────────
def start_recording(out_path: str):
    """ffmpeg start karta hai jo system audio ko 16kHz mono WAV mein record karta hai."""
    log_path = out_path + ".ffmpeg.log"
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "dshow", "-i", f"audio={AUDIO_DEVICE}",   # Windows audio input
        "-ac", "1", "-ar", "16000",                     # mono, 16kHz (Whisper ke liye best)
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=open(log_path, "w"))

    time.sleep(2)
    if proc.poll() is not None:   # ffmpeg turant band ho gaya = kuch galat hai
        print(open(log_path).read())
        raise RuntimeError(
            f"ffmpeg start nahi hua. Audio device ka naam check karo: '{AUDIO_DEVICE}'\n"
            "Naam dekhne ke liye: ffmpeg -list_devices true -f dshow -i dummy"
        )
    print("Recording start ho gayi.")
    return proc


def stop_recording(proc):
    """ffmpeg ko 'q' bhejkar aaram se band karta hai (taki WAV file sahi se save ho)."""
    try:
        proc.stdin.write(b"q")
        proc.stdin.flush()
        proc.wait(timeout=15)
    except Exception:
        proc.kill()


# ─── 2. Google Meet join ────────────────────────────────────────────────────────
def join_meet(page, url: str):
    page.goto(url)
    page.wait_for_timeout(5000)

    # Guest ho to naam poochta hai
    name_box = page.locator('input[aria-label="Your name"]')
    if name_box.count():
        name_box.fill(BOT_NAME)

    # Mic aur camera band karo (bot sirf sunta hai)
    for label in ["Turn off microphone", "Turn off camera"]:
        btn = page.locator(f'[aria-label*="{label}"]')
        if btn.count():
            btn.first.click()

    # "Ask to join" (guest) ya "Join now"
    page.get_by_role("button", name=re.compile(r"Ask to join|Join now", re.I)).first.click()
    print("Join request bhej di. Host se 'Admit' karwao...")

    try:
        page.wait_for_selector(LEAVE_BUTTON, timeout=ADMIT_WAIT_SECONDS * 1000)
    except PlaywrightTimeout:
        raise RuntimeError("Bot meeting mein enter nahi ho paya (host ne admit nahi kiya ya meeting guests ko block karti hai).")
    print("Meeting mein enter ho gaya.")


def meeting_active(page) -> bool:
    """Jab tak 'Leave call' button dikhta hai, meeting chal rahi hai."""
    try:
        return page.locator(LEAVE_BUTTON).count() > 0
    except Exception:    # browser window band ho gayi
        return False


# ─── 3. Main ────────────────────────────────────────────────────────────────────
def main():
    if len(sys.argv) != 3:
        print("Usage: python utils/meetingbot.py <meet_link> <output.wav>")
        sys.exit(1)

    url, out_path = sys.argv[1], sys.argv[2]
    if not url.startswith("http"):
        url = "https://" + url
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,   # awaaz capture ke liye visible browser chahiye
            args=[
                "--use-fake-ui-for-media-stream",       # mic/camera permission popup skip
                "--use-fake-device-for-media-stream",   # asli mic/camera use nahi hoga
            ],
        )
        page = browser.new_page()
        recorder = None
        try:
            join_meet(page, url)
            recorder = start_recording(out_path)

            deadline = time.time() + MAX_MINUTES * 60
            while meeting_active(page) and time.time() < deadline:
                time.sleep(5)
            print("Meeting khatam. Recording band kar raha hoon...")
        finally:
            if recorder:
                stop_recording(recorder)
            browser.close()

    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        print("Recording file khaali hai ya bani hi nahi.")
        sys.exit(1)
    print(f"Recording saved: {out_path}")


if __name__ == "__main__":
    main()