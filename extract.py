import json
from pathlib import Path
import requests

INPUT_DIR = Path("data/transcripts")      # Ordner mit deinen .txt-Dateien
OUTPUT_DIR = Path("output")    # hier landen die Ergebnisse
MODEL = "qwen3:8b"
OUTPUT_DIR.mkdir(exist_ok=True)

SCHEMA = {
    "type": "object",
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "aufgabe": {"type": "string"},
                    "person": {"type": "string"},
                    "frist": {"type": "string"},
                },
                "required": ["aufgabe"],
            },
        }
    },
    "required": ["tasks"],
}

for datei in INPUT_DIR.glob("*.txt"):
    text = datei.read_text(encoding="utf-8")

    antwort = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": "Extrahiere alle Aufgaben aus dem Text. Erfinde nichts dazu."},
                {"role": "user", "content": text},
            ],
            "think": False,
            "stream": False,
            "format": SCHEMA,
            "options": {"temperature": 0.1},
        },
        timeout=300,
    )
    antwort.raise_for_status()

    ergebnis = json.loads(antwort.json()["message"]["content"])
    (OUTPUT_DIR / f"{datei.stem}.json").write_text(
        json.dumps(ergebnis, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{datei.name}: {len(ergebnis['tasks'])} Aufgaben")