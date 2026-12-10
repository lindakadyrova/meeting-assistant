import spacy
from spacy.matcher import Matcher

nlp = spacy.load("en_core_web_sm")

with open("data/transcripts/meeting01.txt", "r", encoding="utf-8") as f:
    text = f.read()

new_text =  text.replace("\n", " ")
newer_text = new_text.replace("\\n", " ")
newer_text =  newer_text.replace("interview's", "interview is")
# AI assistance was used to identify and handle an ambiguity in spaCy's tokenization and POS tagging. 
# In the phrase "interview's tomorrow", spaCy incorrectly interpreted `'s` as a possessive marker instead of the contraction "is". 
# AI helped identify this issue and develop a simple rule to replace "interview's" with "interview is" before processing the text.
doc = nlp(newer_text)
sents = list(doc.sents)
context_groups = []

for i, sentence in enumerate(sents):
    answer = sentence.text.strip().lower()

    if answer.startswith(("yes", "no")) and i > 0:
        previous_sentence = sents[i - 1]

        if previous_sentence.text.strip().endswith("?"):
            if answer.startswith("yes"):
             response_type = "confirmation"
            else:
             response_type = "rejection"

            print("Antworttyp:", response_type)
            context_groups.append([previous_sentence, sentence])
            combined_context = " ".join(s.text for s in context_groups[-1])
            print("Gemeinsamer Kontext:", combined_context)

for group in context_groups:
    print("\nKontextgruppe:")
    for sentence in group:
        print("-", sentence.text)


matcher = Matcher(nlp.vocab)

matcher.add("TO_GO", [[
    {"LEMMA": "be", "TAG": {"IN": ["VBP", "VBZ", "VBD"]}},
    {"LEMMA": "go"},
    {"LOWER": "to"},
    {"POS": "VERB"}
]])

matcher.add("PROGRESSIVE", [[
    {"LEMMA": "be", "TAG": {"IN": ["VBP", "VBZ"]}},
   {"TAG": "VBG", "LEMMA": {"IN": ["meet", "interview", "speak", "prepare"]}}
]])

task_sents = set()
seen = set()
task_verbs =  ["speak", "meet", "interview", "let"]
for match_id, start, end in matcher(doc):
    span = doc[start:end]
    sentence = span.sent
    has_task_verb = any(t.lemma_ in task_verbs for t in sentence)

    if sentence.text.strip().endswith("?") and not has_task_verb:
        continue
    if sentence.text in seen:
        continue
    seen.add(sentence.text)
    task_sents.add(sentence.text)
    print("\nGefundener Satz:", sentence.text)

    for token in sentence:
        if token.pos_ == "PRON" and token.dep_ == "dobj":

            index = sents.index(sentence)

            if index > 0:
                previous_sentence = sents[index - 1]
                print("Vorheriger Satz:", previous_sentence.text)

    for word in sentence:
        if word.ent_type_ == "DATE":
            print("Deadline:", word.text)


deadline_words = ["today", "tomorrow", "this week", "next month"]

deadline_sents = set()
for ent in doc.ents:
    if ent.label_ == "DATE" and ent.text.lower() in deadline_words:
        deadline_sents.add(ent.sent.text)

for s in deadline_sents & task_sents:
    print(s)
