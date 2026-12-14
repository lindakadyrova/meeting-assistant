
from faster_whisper import WhisperModel
from pathlib import Path
from tkinter import Tk, filedialog


def select_audio_file():
    root = Tk()
    root.withdraw()

    audio_path = filedialog.askopenfilename(
        title="Select an audio file",
        filetypes=[
            ("Audio files", "*.mp3 *.wav *.m4a *.flac"),
            ("All files", "*.*")
        ]
    )

    root.destroy()

    if not audio_path:
        return None

    return audio_path


def transcribe_audio(audio_path: str) -> str:
    if not Path(audio_path).exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    print("\nLoading audio file...")
    print("Preparing Whisper model...")

    model = WhisperModel("base", device="cpu", compute_type="int8")

    print("Transcription in progress. Please wait...")

    segments, info = model.transcribe(
        audio_path,
        language="de"
    )

    transcript_parts = []

    for segment in segments:
        transcript_parts.append(segment.text.strip())
        print(".", end="", flush=True)

    transcript = "\n".join(transcript_parts)

    print("\nTranscription completed!")

    return transcript


def save_transcript(transcript: str, audio_path: str) -> str:
    output_dir = Path("data/transcripts")
    output_dir.mkdir(parents=True, exist_ok=True)

    base_path = output_dir / f"{Path(audio_path).stem}.txt"
    output_path = base_path

    counter = 1

    while output_path.exists():
        output_path = output_dir / f"{Path(audio_path).stem}({counter}).txt"
        counter += 1

    with open(output_path, "w", encoding="utf-8") as file:
        file.write(transcript)

    return str(output_path)