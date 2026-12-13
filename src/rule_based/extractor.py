from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
import re
from typing import Optional

import spacy
from spacy.tokens import Span, Token

try:
    import dateparser  # type: ignore
except ImportError:
    dateparser = None


nlp = spacy.load("en_core_web_sm")

ACTION_VERBS = {
    "send", "contact", "prepare", "speak", "meet", "interview",
    "organise", "organize", "create", "write", "complete", "finish",
    "check", "review", "discuss", "update", "inform", "mention",
    "deliver", "arrange", "call", "email", "submit", "share",
    "provide", "confirm", "fix", "deploy", "build", "design",
    "schedule", "draft", "finalize", "follow", "set", "merge",
    "push", "verify", "clean", "document", "analyze", "configure",
    "resolve", "assign", "test", "implement", "refactor", "track",
    "book", "invite", "ping", "align", "monitor", "continue",
}

WEAK_VERBS = {
    "go", "be", "have", "do", "say", "think", "know", "want",
    "need", "like", "seem", "get", "keep", "make", "take",
}

NON_BINDING = {"could", "might", "may", "should", "would"}
OBLIGATION_VERBS = {"need", "have", "get"}
PLAN_VERBS = {"plan", "intend", "aim", "commit", "promise"}

# Wörter, die NIEMALS als Owner-Name durchgehen dürfen
INVALID_OWNER_WORDS = {
    "i", "me", "my", "mine", "we", "us", "our", "ours",
    "you", "your", "yours", "he", "him", "his", "she", "her", "hers",
    "they", "them", "their", "it", "its",
    "speaker", "unknown", "team", "everyone", "everybody", "someone", "anyone",
    "today", "tomorrow", "yesterday", "tonight", "now", "here", "there",
    "scrum", "master", "developer", "support", "qa", "backend", "frontend",
    "customer", "client", "manager", "admin", "user", "example", "devtalk",
}

SPEAKER_LINE_RE = re.compile(
    r"^(?:\[\d{1,2}:\d{2}(?::\d{2})?\]\s*)?\[?([A-Za-z][A-Za-z0-9 _.-]{0,30})\]?:\s*(.+)$"
)

INTRO_NAME_RE = re.compile(
    r"\b(?:i'?m|i am|my name is|this is)\s+([A-Z][a-zA-Z-]{1,20})\b"
)
HANDOFF_TO_RE = re.compile(
    r"\b(?:begin with|start with|over to|hand over to|pass to|next is)\s+([A-Z][a-zA-Z-]{1,20})\b",
    re.IGNORECASE,
)
TURN_QUESTION_RE = re.compile(
    r"^\s*([A-Z][a-zA-Z-]{1,20}),\s+(?:what about you|your turn|go ahead|how about you)\b",
    re.IGNORECASE,
)
THANKS_NAME_RE = re.compile(
    r"\bthanks(?: for sharing)?,\s+([A-Z][a-zA-Z-]{1,20})\b",
    re.IGNORECASE,
)
BACK_TO_HOST_RE = re.compile(r"\b(?:back to me|my turn)\b", re.IGNORECASE)

IDIOM_COMMIT_RE = re.compile(
    r"\b(?:i'?m|i am)\s+on\s+it\b|\bleave\s+(?:it|this|that)\s+to\s+me\b|\bconsider\s+it\s+done\b|\bput\s+me\s+down\s+for\b",
    re.IGNORECASE,
)

DEADLINE_RE = re.compile(
    r"\b(?:by|before|until|till|due\s+(?:by|on)?|within|at)\s+"
    r"(?:eod|eow|eom|end\s+of\s+(?:the\s+)?(?:day|week|month|sprint)|"
    r"tomorrow|today|tonight|noon|midnight|"
    r"(?:next|this)\s+(?:week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"(?:in\s+\d+\s+(?:days?|weeks?|hours?))|"
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"(?:\s+(?:morning|afternoon|evening|at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?))?|"
    r"\d{1,2}(?::\d{2})?\s*(?:am|pm))\b|\b(?:asap|today|tomorrow|tonight|eod|eow)\b",
    re.IGNORECASE,
)


@dataclass
class TaskItem:
    owner: str
    task: str
    deadline: str
    deadline_iso: Optional[str]
    confidence: float
    reason: str
    source: str


def is_valid_person_name(name: Optional[str]) -> bool:
    """Prüft streng, ob ein String ein echter Personenname ist (keine Pronomen/Rollen)."""
    if not name:
        return False
    cleaned = name.strip(" ,.;:!?[]()")
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 30:
        return False
    parts = cleaned.split()
    if len(parts) > 3:
        return False
    for part in parts:
        if part.lower() in INVALID_OWNER_WORDS:
            return False
        if not part[0].isupper() or not re.match(r"^[A-Za-z-]+$", part):
            return False
    return True


def clean_person_name(name: Optional[str]) -> str:
    if not name:
        return "unknown"
    cleaned = name.strip(" ,.;:!?[]()")
    return cleaned if is_valid_person_name(cleaned) else "unknown"


def extract_known_names(transcript: str) -> list[str]:
    """Sammelt vorab alle wahrscheinlichen Teilnehmernamen aus dem Transkript."""
    names: list[str] = []

    def add_if_valid(candidate: Optional[str]) -> None:
        if is_valid_person_name(candidate):
            assert candidate is not None
            c = candidate.strip()
            if c not in names:
                names.append(c)

    # 1. Aus strukturierten Sprecher-Mustern
    for line in transcript.splitlines():
        line = line.strip()
        if not line:
            continue
        for rx in (SPEAKER_LINE_RE, INTRO_NAME_RE, HANDOFF_TO_RE, TURN_QUESTION_RE, THANKS_NAME_RE):
            m = rx.search(line)
            if m:
                add_if_valid(m.group(1))

    # 2. Aus spaCy PERSON-Entities
    doc = nlp(transcript)
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            add_if_valid(ent.text)

    return names


def split_speaker_turns(transcript: str, known_names: list[str]) -> list[tuple[Optional[str], str]]:
    """
    Ordnet Textabschnitte dem jeweils aktiven Sprecher (nur echte Namen) zu.
    Wenn kein echter Name sicher erkennbar ist, bleibt speaker = None (-> later 'unknown').
    """
    turns: list[tuple[Optional[str], str]] = []
    cur_speaker: Optional[str] = None
    host_speaker: Optional[str] = None
    buf: list[str] = []

    def flush_buf() -> None:
        nonlocal buf
        if buf:
            turns.append((cur_speaker, " ".join(buf).strip()))
            buf = []

    for raw_line in transcript.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        # Explizite "Name: Text"-Zeile
        m_line = SPEAKER_LINE_RE.match(line)
        if m_line:
            cand = clean_person_name(m_line.group(1))
            flush_buf()
            cur_speaker = cand if cand != "unknown" else None
            if cur_speaker and host_speaker is None:
                host_speaker = cur_speaker
            buf.append(m_line.group(2).strip())
            continue

        # Direkte Turn-Übergabe ("Patty, what about you?" / "Raymond, your turn.")
        m_turn_q = TURN_QUESTION_RE.match(line)
        if m_turn_q and is_valid_person_name(m_turn_q.group(1)):
            flush_buf()
            cur_speaker = m_turn_q.group(1).strip()
            buf.append(line)
            continue

        # Moderation gibt ab ("Let's begin with Kaffee.")
        m_handoff = HANDOFF_TO_RE.search(line)
        if m_handoff and is_valid_person_name(m_handoff.group(1)):
            flush_buf()
            cur_speaker = m_handoff.group(1).strip()
            buf.append(line)
            continue

        # Moderation holt zurück ("Now back to me.")
        if BACK_TO_HOST_RE.search(line) and host_speaker:
            flush_buf()
            cur_speaker = host_speaker
            buf.append(line)
            continue

        # Vorstellung ("I'm Maya...")
        m_intro = INTRO_NAME_RE.search(line)
        if m_intro and is_valid_person_name(m_intro.group(1)):
            intro_name = m_intro.group(1).strip()
            if host_speaker is None:
                host_speaker = intro_name
            flush_buf()
            cur_speaker = intro_name
            buf.append(line)
            continue

        buf.append(line)

    flush_buf()
    return turns


def normalize_utterance(text: str) -> str:
    text = text.replace("\\n", " ").replace("\n", " ")
    text = re.sub(r"\b(\w+)'ll\b", r"\1 will", text, flags=re.IGNORECASE)
    text = re.sub(r"\bwon't\b", "will not", text, flags=re.IGNORECASE)
    text = re.sub(r"\bcan't\b", "can not", text, flags=re.IGNORECASE)
    text = re.sub(r"\bdon't\b", "do not", text, flags=re.IGNORECASE)
    text = re.sub(r"\bgonna\b", "going to", text, flags=re.IGNORECASE)
    text = re.sub(r"\bwanna\b", "want to", text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def verb_chain(verb: Token) -> list[Token]:
    chain = [verb]
    cur = verb
    seen = {verb.i}
    while cur.dep_ in ("xcomp", "conj", "ccomp", "advcl") and cur.head is not cur and cur.head.i not in seen:
        cur = cur.head
        seen.add(cur.i)
        chain.append(cur)
    return chain


def children_aux(verb: Token) -> list[Token]:
    return [c for c in verb.children if c.dep_ in ("aux", "auxpass")]


def has_negation(chain: list[Token]) -> bool:
    for v in chain:
        if any(c.dep_ == "neg" or c.lower_ in {"never", "not"} for c in v.children):
            return True
    return False


def is_true_imperative(verb: Token, sentence: Span) -> bool:
    if verb.tag_ != "VB" or verb.lemma_.lower() not in ACTION_VERBS:
        return False
    if sentence.text.strip().endswith("?"):
        return False
    if verb.lemma_.lower() == "let":
        return False
    if verb.dep_ == "xcomp":
        return False
    has_subj = any(c.dep_ in ("nsubj", "nsubjpass") for c in verb.children)
    return not has_subj


def classify_action(verb: Token, sentence: Span) -> tuple[bool, str, float]:
    chain = verb_chain(verb)

    if has_negation(chain):
        return False, "negated", 0.0

    for v in chain:
        if any(a.lemma_.lower() in NON_BINDING for a in children_aux(v)):
            return False, "non-binding", 0.0

    for v in chain:
        if any(a.lemma_.lower() == "will" for a in children_aux(v)):
            return True, "will", 0.85

    for v in chain:
        if v.dep_ in ("xcomp", "advcl", "ccomp") and v.head is not v:
            head = v.head
            has_to = any(c.lower_ == "to" and c.dep_ in ("aux", "mark") for c in v.children)
            if has_to and head.lemma_.lower() in OBLIGATION_VERBS:
                return True, f"obligation:{head.lemma_.lower()}", 0.80
            if head.lemma_.lower() == "go" and head.tag_ == "VBG":
                if has_to or any(a.lemma_.lower() == "be" for a in children_aux(head)):
                    return True, "going_to", 0.80
            if has_to and head.lemma_.lower() in PLAN_VERBS:
                return True, f"plan:{head.lemma_.lower()}", 0.78

    if is_true_imperative(verb, sentence):
        return True, "imperative", 0.72

    if sentence.text.strip().endswith("?"):
        first_lower = sentence[0].lower_ if len(sentence) > 0 else ""
        if first_lower in {"can", "could", "would", "will"} and verb.lemma_.lower() in ACTION_VERBS:
            return True, f"request:{first_lower}", 0.70
        return False, "question", 0.0

    return False, "no-marker", 0.0


def resolve_owner(
    verb: Token,
    sentence: Span,
    speaker: Optional[str],
    prev_speaker: Optional[str],
    next_speaker: Optional[str],
    known_names: list[str],
    reason: str,
) -> tuple[str, float]:
    """
    Gibt ausschließlich einen echten Personennamen zurück – sonst 'unknown'.
    """
    # 1. Direkte Ansprache (Vocative) bei Aufforderungen ("Patty, can you...")
    if reason.startswith("request:") or reason == "imperative":
        for ent in sentence.ents:
            if ent.label_ == "PERSON" and is_valid_person_name(ent.text):
                if ent.root.dep_ in ("vocative", "npadvmod") or ent.start == sentence.start:
                    return clean_person_name(ent.text), 0.14
        for name in known_names:
            if re.match(rf"^{re.escape(name)}\b", sentence.text.strip(), re.IGNORECASE):
                return name, 0.14

    # 2. Subjekt des Verbs prüfen
    for v in verb_chain(verb):
        subj = next((c for c in v.children if c.dep_ in ("nsubj", "nsubjpass")), None)
        if subj is None:
            continue

        s_lower = subj.lower_

        # "I" -> aktueller Sprecher, FALLS ein echter Name bekannt ist
        if s_lower == "i":
            valid_spk = clean_person_name(speaker)
            if valid_spk != "unknown":
                return valid_spk, 0.14
            return "unknown", 0.0

        # "you" -> angesprochene Person im Dialog, FALLS ein echter Name bekannt ist
        if s_lower == "you":
            if reason.startswith("request:") and prev_speaker and prev_speaker != speaker:
                valid_prev = clean_person_name(prev_speaker)
                if valid_prev != "unknown":
                    return valid_prev, 0.10
            if next_speaker and next_speaker != speaker:
                valid_next = clean_person_name(next_speaker)
                if valid_next != "unknown":
                    return valid_next, 0.08
            return "unknown", 0.0

        # "we" / "they" / allgemeine Nomen -> kein einzelner Personenname
        if s_lower in {"we", "they", "he", "she", "it"}:
            return "unknown", 0.0

        # Expliziter Personenname im Subjekt
        for ent in sentence.ents:
            if ent.label_ == "PERSON" and ent.start <= subj.i < ent.end:
                valid_ent = clean_person_name(ent.text)
                if valid_ent != "unknown":
                    return valid_ent, 0.14

        if subj.pos_ == "PROPN" and is_valid_person_name(subj.text):
            return subj.text, 0.14

        return "unknown", 0.0

    # 3. Imperativ ohne explizites Subjekt -> ggf. genannter Name oder nächster Sprecher
    if reason == "imperative":
        for name in known_names:
            if name != speaker and re.search(rf"\b{re.escape(name)}\b", sentence.text, re.IGNORECASE):
                return name, 0.10
        if next_speaker and next_speaker != speaker:
            valid_next = clean_person_name(next_speaker)
            if valid_next != "unknown":
                return valid_next, 0.06

    return "unknown", 0.0


def parse_deadline_iso(raw_deadline: str, ref_date: datetime) -> Optional[str]:
    if not raw_deadline:
        return None
    cleaned = re.sub(
        r"^(?:by|before|until|till|due\s+(?:by|on)?|within|at)\s+",
        "",
        raw_deadline.strip(),
        flags=re.IGNORECASE,
    ).strip()
    low = cleaned.lower()

    if low in {"today", "tonight", "eod"}:
        return ref_date.date().isoformat()
    if low == "tomorrow":
        return (ref_date + timedelta(days=1)).date().isoformat()
    if low in {"asap", "eow", "eom"}:
        return None

    if dateparser is not None:
        dt = dateparser.parse(
            cleaned,
            settings={
                "RELATIVE_BASE": ref_date,
                "PREFER_DATES_FROM": "future",
                "RETURN_AS_TIMEZONE_AWARE": False,
            },
        )
        if dt:
            return dt.date().isoformat()
    return None


def find_deadline(sentence: Span, ref_date: datetime) -> tuple[str, Optional[str]]:
    m = DEADLINE_RE.search(sentence.text)
    if m:
        raw = m.group(0).strip()
        return raw, parse_deadline_iso(raw, ref_date)

    for ent in sentence.ents:
        if ent.label_ in ("DATE", "TIME"):
            raw = ent.text.strip()
            return raw, parse_deadline_iso(raw, ref_date)

    return "", None


def clean_task_phrase(verb: Token, deadline_raw: str = "") -> str:
    skip: set[int] = set()
    for c in verb.children:
        if c.dep_ in ("conj", "cc"):
            skip.update(t.i for t in c.subtree)

    toks = [t for t in verb.subtree if t.i not in skip]
    text = " ".join(t.text for t in toks)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text).strip(" ,.;:")
    text = re.sub(r"^to\s+", "", text, flags=re.IGNORECASE).strip()

    text = re.sub(
        r"^(?:today|tomorrow|tonight|this week|next week)?,?\s*(?:i|we|you|[A-Z][a-z]+)\s+(?:will|going to|am going to|need to|have to|plan to)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

    if deadline_raw:
        trimmed = re.sub(rf"\b{re.escape(deadline_raw)}\b[,.;:!?]*$", "", text, flags=re.IGNORECASE).strip(" ,.;:")
        if len(trimmed.split()) >= 2:
            text = trimmed

    return text.strip(" ,.;:")


def deduplicate_tasks(items: list[TaskItem]) -> list[TaskItem]:
    unique: list[TaskItem] = []
    for item in items:
        norm_task = re.sub(r"[^a-z0-9 ]+", "", item.task.lower()).strip()
        merged = False
        for i, existing in enumerate(unique):
            ex_norm = re.sub(r"[^a-z0-9 ]+", "", existing.task.lower()).strip()
            if existing.owner.lower() == item.owner.lower() and (
                norm_task == ex_norm or norm_task in ex_norm or ex_norm in norm_task
            ):
                if len(item.task) > len(existing.task):
                    unique[i] = item
                merged = True
                break
        if not merged:
            unique.append(item)
    return unique


def extract_tasks(
    transcript: str,
    reference_date: Optional[datetime] = None,
    min_confidence: float = 0.65,
) -> list[dict]:
    ref_date = reference_date or datetime.now()
    known_names = extract_known_names(transcript)
    turns = split_speaker_turns(transcript, known_names)

    results: list[TaskItem] = []

    for idx, (speaker, raw_text) in enumerate(turns):
        prev_speaker = turns[idx - 1][0] if idx > 0 else None
        next_speaker = turns[idx + 1][0] if idx + 1 < len(turns) else None

        doc = nlp(normalize_utterance(raw_text))
        sents = list(doc.sents)

        for s_idx, sentence in enumerate(sents):
            s_text = sentence.text.strip()
            if not s_text:
                continue

            # Beispielsätze ("For example, ...") überspringen
            if s_text.lower().startswith("for example"):
                continue

            if IDIOM_COMMIT_RE.search(s_text) and s_idx > 0:
                prev_task = clean_task_phrase(sents[s_idx - 1].root)
                if len(prev_task.split()) >= 2:
                    dl, dl_iso = find_deadline(sentence, ref_date)
                    owner = clean_person_name(speaker)
                    conf = round(min(1.0, 0.78 + (0.08 if dl else 0.0)), 2)
                    if conf >= min_confidence:
                        results.append(
                            TaskItem(
                                owner=owner,
                                task=prev_task,
                                deadline=dl,
                                deadline_iso=dl_iso,
                                confidence=conf,
                                reason="idiom_commitment",
                                source=s_text,
                            )
                        )
                continue

            for token in sentence:
                if token.pos_ != "VERB":
                    continue
                lemma = token.lemma_.lower()
                if lemma in WEAK_VERBS or lemma not in ACTION_VERBS:
                    continue

                ok, reason, base_conf = classify_action(token, sentence)
                if not ok:
                    continue

                owner, owner_bonus = resolve_owner(
                    verb=token,
                    sentence=sentence,
                    speaker=speaker,
                    prev_speaker=prev_speaker,
                    next_speaker=next_speaker,
                    known_names=known_names,
                    reason=reason,
                )
                deadline_raw, deadline_iso = find_deadline(sentence, ref_date)
                deadline_bonus = 0.06 if deadline_raw else 0.0
                confidence = round(min(1.0, base_conf + owner_bonus + deadline_bonus), 2)

                if confidence < min_confidence:
                    continue

                phrase = clean_task_phrase(token, deadline_raw=deadline_raw)
                if len(phrase.split()) < 2:
                    continue

                results.append(
                    TaskItem(
                        owner=owner,
                        task=phrase,
                        deadline=deadline_raw,
                        deadline_iso=deadline_iso,
                        confidence=confidence,
                        reason=reason,
                        source=s_text,
                    )
                )

    return [asdict(item) for item in deduplicate_tasks(results)]

