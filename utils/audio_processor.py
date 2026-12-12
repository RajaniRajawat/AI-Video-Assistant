import os
import sys
import subprocess
from datetime import datetime

import yt_dlp
from pydub import AudioSegment

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def download_youtube_audio(url: str) -> str:
    output_path = os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = os.path.splitext(ydl.prepare_filename(info))[0] + ".wav"
    return filename


def record_google_meet(url: str) -> str:
    """Meet bot ko alag process mein chalata hai aur recorded WAV ka path deta hai."""
    out_path = os.path.join(DOWNLOAD_DIR, f"meet_{datetime.now():%Y%m%d_%H%M%S}.wav")
    bot_script = os.path.join(os.path.dirname(__file__), "meetingbot.py")

    # Alag process isliye: Playwright Streamlit ke andar seedha chalane par Windows par error deta hai
    result = subprocess.run([sys.executable, bot_script, url, out_path])

    if result.returncode != 0 or not os.path.exists(out_path):
        raise RuntimeError("Meet recording fail ho gayi. Terminal ke logs check karo.")
    return out_path


def convert_to_wav(input_path: str) -> str:
    """Convert any audio/video file to WAV format using pydub."""
    output_path = os.path.splitext(input_path)[0] + "_converted.wav"
    audio = AudioSegment.from_file(input_path)
    audio = audio.set_channels(1).set_frame_rate(16000)  # 16khz
    audio.export(output_path, format="wav")
    return output_path


def chunk_audio(wav_path: str, chunk_minutes: int = 10) -> list:
    audio = AudioSegment.from_wav(wav_path)
    chunk_ms = chunk_minutes * 60 * 1000

    chunks = []
    for i, start in enumerate(range(0, len(audio), chunk_ms)):
        chunk = audio[start: start + chunk_ms]
        chunk_path = f"{wav_path}_chunk_{i}.wav"
        chunk.export(chunk_path, format="wav")
        chunks.append(chunk_path)

    return chunks


def process_input(source: str) -> list:
    if "meet.google.com" in source:
        print("Detected Google Meet link. Bot meeting join kar raha hai...")
        wav_path = record_google_meet(source)   # ye pehle se 16kHz mono WAV hai
    elif source.startswith("http://") or source.startswith("https://"):
        print("Detected YouTube URL. Downloading audio...")
        wav_path = download_youtube_audio(source)
    else:
        print("Detected local file. Converting to WAV...")
        wav_path = convert_to_wav(source)

    print("Chunking audio...")
    chunks = chunk_audio(wav_path)
    print(f"Audio ready — {len(chunks)} chunk(s) created.")
    return chunks