import json
from pathlib import Path
import requests
from src.database import init_db, save_tasks

INPUT_DIR = Path("data/transcripts")
OUTPUT_DIR = Path("output")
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
                    "owner": {"type": "string"},
                    "task": {"type": "string"},
                    "deadline": {"type": "string"},
                },
                "required": ["owner", "task", "deadline"],
            },
        }
    },
    "required": ["tasks"],
}

SYSTEM_PROMPT = (
    "Extract only concrete, actionable tasks from the meeting transcript. "
    "Ignore general remarks or warnings. "
    "'owner' = the person responsible for the task. "
    "'task' = short description in English, without the person's name. "
    "'deadline' = the deadline as stated in the transcript, "
    "or an empty string if none was mentioned. "
    "Do not invent anything. Respond in English. If you are not 100% sure who the owner is leave it as \"unknown\""
)

init_db()

for file in INPUT_DIR.glob("*.txt"):
    text = file.read_text(encoding="utf-8")

    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            "think": False,
            "stream": False,
            "format": SCHEMA,
            "options": {"temperature": 0.1, "num_ctx": 16384},
        },
        timeout=300,
    )
    response.raise_for_status()

    result = json.loads(response.json()["message"]["content"])
    save_tasks(result["tasks"], file.stem, "llm")
    (OUTPUT_DIR / f"{file.stem}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"{file.name}: {len(result['tasks'])} tasks")