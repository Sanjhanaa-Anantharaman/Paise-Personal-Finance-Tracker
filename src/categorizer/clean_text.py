import re

LONG_REFERENCE_RE = re.compile(r"\b\d{6,}\b")
PUNCTUATION_RE = re.compile(r"[^a-z0-9\s]")
WHITESPACE_RE = re.compile(r"\s+")


def clean_narration(text: str) -> str:
    cleaned = LONG_REFERENCE_RE.sub(" ", str(text).lower())
    cleaned = PUNCTUATION_RE.sub(" ", cleaned)
    return WHITESPACE_RE.sub(" ", cleaned).strip()