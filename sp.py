
import spacy
from spacy.matcher import Matcher
from src.database import init_db, save_tasks

nlp = spacy.load("en_core_web_sm")

with open("data/transcripts/meeting01.txt", "r", encoding="utf-8") as f:
    text = f.read()

new_text = text.replace("\n", " ")
new_text = new_text.replace("\\n", " ")
new_text = new_text.replace("interview's", "interview is")

doc = nlp(new_text)
sents = list(doc.sents)

# Kontextgruppen für Ja-/Nein-Antworten
context_groups = []

for i, sentence in enumerate(sents):
    answer = sentence.text.strip().lower()

    if answer.startswith(("yes", "no")) and i > 0:
        previous_sentence = sents[i - 1]

        if previous_sentence.text.strip().endswith("?"):
            response_type = (
                "confirmation" if answer.startswith("yes")
                else "rejection"
            )

            context_groups.append([previous_sentence, sentence])

            combined_context = " ".join(
                s.text for s in context_groups[-1]
            )

            print("Antworttyp:", response_type)
            print("Gemeinsamer Kontext:", combined_context)


matcher = Matcher(nlp.vocab)

matcher.add("TO_GO", [[
    {"LEMMA": "be", "TAG": {"IN": ["VBP", "VBZ", "VBD"]}},
    {"LEMMA": "go"},
    {"LOWER": "to"},
    {"POS": "VERB"}
]])

matcher.add("PROGRESSIVE", [[
    {"LEMMA": "be", "TAG": {"IN": ["VBP", "VBZ"]}},
    {"TAG": "VBG", "LEMMA": {
        "IN": ["meet", "interview", "speak", "prepare"]
    }}
]])

task_sents = []
seen = set()

task_verbs = ["speak", "meet", "interview", "let"]

for match_id, start, end in matcher(doc):
    sentence = doc[start:end].sent
    sentence_text = sentence.text.strip()

    has_task_verb = any(
        token.lemma_ in task_verbs for token in sentence
    )

    if sentence_text.endswith("?") and not has_task_verb:
        continue

    if sentence_text not in seen:
        seen.add(sentence_text)
        task_sents.append(sentence)

# Aufgaben mit Verantwortlichen und Deadlines vorbereiten
tasks = []

for sentence in task_sents:
    deadline = ""

    for word in sentence:
        if word.ent_type_ == "DATE":
            deadline = word.text
            break

    task = {
        "owner": "unknown",
        "task": sentence.text.strip(),
        "deadline": deadline
    }

    tasks.append(task)

    print("\nGefundene Aufgabe:", task["task"])
    print("Verantwortlicher:", task["owner"])
    print("Deadline:", task["deadline"] or "Keine angegeben")

# Datenbank initialisieren und Aufgaben speichern
init_db()
save_tasks(tasks, "meeting01", "rule_based")

print(f"\n{len(tasks)} Aufgaben in SQLite gespeichert.")
