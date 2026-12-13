"""Conservative handling of imported exam instructions, including pre-existing tracks."""
import re

GROUP_HEAD_RE = re.compile(r"^(?:Conversation|Passage|Recording)\s+(?:One|Two|Three|1|2|3)\.?$", re.I)
EXPLICIT_DIRECTION_RE = re.compile(
    r"(?:^Directions(?:\s*[:.：]|$)|\bCollege English Test\b|\bListening Comprehension\b|"
    r"\bIn this (?:part|section),?\s+you will hear\b|"
    r"\bAt the end of each (?:conversation|passage|recording|lecture)\b|"
    r"\b(?:Both the|All the|The) (?:conversation|passage|recordings?|listening materials)[^.]*\bonly once\b|"
    r"\bAfter you hear a question\b|\bWhen you hear a question\b|"
    r"\bmark the corresponding letter\b|"
    r"^(?:(?:Section\s+[ABC]|Part 2)\.?$|Now listen\b|Now the news\b|Questions\s+\d+\b|"
    r"Listen (?:to the (?:following|story|conversation|passage)|carefully)\b|"
    r"(?:Please\s+)?(?:Choose|Select) the (?:best|correct) answer\b|"
    r"You (?:will|are going to) hear (?:[\w-]+ ){0,3}(?:conversations?|passages?|recordings?|lectures?)\b)|"
    r"\bThat['’]s the end of\b|试音|请戴上耳机|听力考试)",
    re.I,
)


def protect_narration(segments: list[dict]) -> None:
    """Only infer instruction continuations before a matching exam heading.

    A subtitle may combine an instruction and actual speech. Prefer replaying
    the entire cue to skipping the beginning of the passage or a question.
    """
    before_heading = False
    for segment in reversed(segments):
        if not isinstance(segment, dict):
            before_heading = False
            continue
        if segment.get("kind") != "direction":
            if segment.get("section") == "Directions" and not segment.get("group"):
                segment["section"] = "听力正文"
            before_heading = False
            continue
        text = str(segment.get("en") or "").strip()
        if GROUP_HEAD_RE.fullmatch(text):
            before_heading = True
            continue
        parts = re.split(r"(?<=[.!?。！？])\s+", text)
        explicit = [bool(EXPLICIT_DIRECTION_RE.search(p) or GROUP_HEAD_RE.fullmatch(p)) for p in parts]
        mixed = any(explicit) and not all(explicit)
        if mixed or (not before_heading and not any(explicit)):
            segment["kind"] = "passage"
            if segment.get("section") == "Directions" and not segment.get("group"):
                segment["section"] = "听力正文"
            before_heading = False
        if re.match(r"^Section\s+[ABC]\b", text, re.I):
            before_heading = False
