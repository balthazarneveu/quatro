"""Record the phrases of the games with Piper, an offline speech synthesizer.

Only needed to change the phrases: the games play the recorded files.

    python -m venv piper && piper/bin/pip install piper-tts
    piper/bin/python -m piper.download_voices fr_FR-siwis-medium
    PYTHONPATH=src python script/create_voice.py piper/bin/python

The voice was trained on the SIWIS French Speech Synthesis Database (CC BY 4.0).
Names of phrases can be added at the end, to record only these ones.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from quatro.sound.voice import PHRASES, VOICE_FOLDER

MODEL = "fr_FR-siwis-medium"
SLOWNESS = "1.12"  # Easier to understand for young children
TRIM = "silenceremove=start_periods=1:start_threshold=-50dB"
# Without the silence at both ends, and always with the same volume
FILTERS = f"{TRIM},areverse,{TRIM},areverse,loudnorm=I=-15:TP=-1.5,apad=pad_dur=0.12"


def record(python: str, name: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        wav = Path(folder) / "voice.wav"
        command = [python, "-m", "piper", "-m", MODEL, "--length-scale", SLOWNESS]
        command += ["-f", str(wav)]
        subprocess.run(command, input=PHRASES[name].encode(), check=True)
        command = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", FILTERS]
        command += ["-ar", "44100", "-c:a", "libvorbis", "-q:a", "4"]
        subprocess.run(command + [str(VOICE_FOLDER / f"{name}.ogg")], check=True)


if __name__ == "__main__":
    VOICE_FOLDER.mkdir(exist_ok=True)
    for phrase in sys.argv[2:] or PHRASES:
        record(sys.argv[1], phrase)
