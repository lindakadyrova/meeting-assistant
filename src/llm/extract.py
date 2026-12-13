import json
import requests

MODEL = "qwen3:8b"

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
    "Do not invent anything. Respond in English. "
    "If you are not sure who the owner is, use 'unknown'."
)


def extract_tasks(transcript: str) -> list[dict]:
    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": transcript},
            ],
            "think": False,
            "stream": False,
            "format": SCHEMA,
            "options": {
                "temperature": 0.1,
                "num_ctx": 16384
            },
        },
        timeout=300,
    )

    response.raise_for_status()

    result = json.loads(response.json()["message"]["content"])
    tasks = result["tasks"]

    for task in tasks:
        if not all(key in task for key in ("owner", "task", "deadline")):
            raise ValueError("Ungültiges Aufgabenformat vom LLM.")

    return tasks