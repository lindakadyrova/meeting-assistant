
import spacy
from spacy.matcher import Matcher

nlp = spacy.load("en_core_web_sm")

def extract_tasks(transcript: str) -> list[dict]:
    new_text = transcript.replace("\n", " ")
    new_text = new_text.replace("\\n", " ")
    new_text = new_text.replace("interview's", "interview is")

    doc = nlp(new_text)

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

    tasks = []

    for sentence in task_sents:
        deadline = ""

        for word in sentence:
            if word.ent_type_ == "DATE":
                deadline = word.text
                break

        tasks.append({
            "owner": "unknown",
            "task": sentence.text.strip(),
            "deadline": deadline
        })

    return tasks
