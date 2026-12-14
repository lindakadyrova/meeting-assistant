from pathlib import Path
from src.transcription import transcribe_audio, save_transcript, select_audio_file
from src.transcription import transcribe_audio, save_transcript
from src.database import init_db, save_tasks
from src.llm.extract import extract_tasks as extract_llm
from src.rule_based.extractor import extract_tasks as extract_rule_based


def main():
    init_db()

    print("\nWelche Extraktionsmethode möchtest du verwenden?")
    print("1 - Rule-based")
    print("2 - LLM")
    print("3 - Beide")

    choice = input("\nDeine Auswahl: ").strip()

    if choice not in ("1", "2", "3"):
        print("Ungültige Auswahl.")
        return

    user_input = select_audio_file()

    if not user_input:
        print("Keine Audiodatei ausgewählt.")
        return
    try:
        audio_path = Path(user_input).expanduser().resolve()

        transcript = transcribe_audio(str(audio_path))
        saved_path = save_transcript(transcript, str(audio_path))

        print(f"\nTranskript gespeichert unter: {saved_path}")

        meeting = audio_path.stem

        if choice in ("1", "3"):
            tasks = extract_rule_based(transcript)
            save_tasks(tasks, meeting, "rule_based")

            print(f"\nRule-based: {len(tasks)} Aufgaben")
            for task in tasks:
                print(task)

        if choice in ("2", "3"):
            tasks = extract_llm(transcript)
            save_tasks(tasks, meeting, "llm")

            print(f"\nLLM: {len(tasks)} Aufgaben")
            for task in tasks:
                print(task)

    except FileNotFoundError as error:
        print(f"Datei nicht gefunden: {error}")

    except PermissionError as error:
        print(f"Keine Berechtigung: {error}")

    except Exception as error:
        print(f"Fehler: {error}")


if __name__ == "__main__":
    main()
