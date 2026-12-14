
# Privacy-Oriented Meeting Assistant

A privacy-oriented meeting assistant for automatic meeting transcription and action item extraction.

## About

Meetings often contain important information, decisions, and tasks. However, responsibilities and deadlines can easily get lost after a meeting.

This project aims to develop a meeting assistant that processes meeting recordings locally and automatically extracts relevant information.

The system uses local speech-to-text processing with Whisper and compares different approaches for information extraction:

1. **Rule-based approach** – Extracting tasks using predefined rules and patterns with spaCy.
2. **LLM-based approach** – Using a locally running Large Language Model (LLM) to identify and extract tasks.
3. **Hybrid approach** – Combining rule-based methods with an LLM (planned).

The extracted information focuses on:

- Tasks
- Responsible persons
- Deadlines

## Privacy

Privacy is a central aspect of this project. Audio transcription and information extraction are designed to run locally, avoiding external cloud-based processing.

Whisper is used for local speech-to-text transcription, while Ollama provides local execution of the LLM.

## Project Structure

```text
meeting-assistant/
├── data/              # Audio files, transcripts and database
├── src/               # Application source code
│   ├── llm/           # LLM-based extraction
│   ├── rule_based/    # Rule-based extraction
│   ├── evaluation/    # Evaluation
│   ├── database.py
│   └── transcription.py
├── tests/             # Tests
├── main.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Technology Stack

- **Python 3.12** – Main programming language
- **faster-whisper** – Local speech-to-text transcription
- **spaCy** – Rule-based information extraction
- **Ollama** – Local LLM execution using Qwen
- **SQLite** – Local data storage
- **pytest** – Testing framework

## Installation

### Prerequisites

- Python 3.12
- [Ollama](https://ollama.com/download) installed locally
- Qwen model (`qwen3:8b`)

### Setup

```bash
git clone https://github.com/lindakadyrova/meeting-assistant.git

cd meeting-assistant

py -3.12 -m venv .venv

.venv\Scripts\activate.bat

pip install -r requirements.txt

python -m spacy download en_core_web_sm

ollama pull qwen3:8b
```

### Run

Start Ollama and execute:

```bash
python main.py
```

Choose between rule-based extraction, LLM-based extraction or both.

## Project Status

Work in progress – Winter Semester 2026/27.

Currently implemented:

- Local audio transcription using faster-whisper
- Rule-based task extraction using spaCy
- LLM-based task extraction using Qwen through Ollama
- SQLite database for storing extracted tasks
- Selection between extraction approaches

The hybrid approach and systematic evaluation are still planned.

## Author

[Linda Kadyrova](https://github.com/lindakadyrova)
