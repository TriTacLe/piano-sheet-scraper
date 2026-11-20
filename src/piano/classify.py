import re

KEYBOARD = r"\b(pianoforte|piano|harpsichord|clavichord|keyboard|klavier)\b"


def classify(instrumentation: str) -> str:
    t = instrumentation.lower().replace("'", "")
    if re.search(r"\b(4|four)[ -]hands?\b|\bpiano duet\b", t):
        return "4hands"
    if re.search(r"\b(2|two) pianos\b", t):
        return "2pianos"
    if not re.search(KEYBOARD, t):
        return "other"
    rest = re.sub(KEYBOARD, " ", t)
    words = re.sub(r"[^a-z ]|\b(and|with|or|solo|left hand)\b", " ", rest).split()
    return "with:" + " ".join(words) if words else "solo"


def matches(category: str | None, want: str | None) -> bool:
    if want is None:
        return category != "other"
    if category is None:
        return True
    if want.startswith("with:"):
        return category.startswith("with:") and want[5:] in category[5:]
    return category == want
