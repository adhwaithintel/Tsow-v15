"""Check that an evidence quote really occurs in the source document."""
import re
from difflib import SequenceMatcher


def _norm(s: str) -> str:
    s = re.sub(r"[‘’]", "'", str(s or ""))
    s = re.sub(r"[“”]", '"', s)
    s = re.sub(r"[–—]", "-", s)
    s = re.sub(r"[•*_`>|]+", " ", s)
    return re.sub(r"\s+", " ", s).strip().casefold()


def verify(quote: str, source_text: str) -> str:
    """'verified' (exact, ignoring case/whitespace), 'partial' (>=80% of the quote is contiguous in the source),
    'unverified' (not found) or 'none' (no quote given)."""
    q = _norm(quote)
    if not q:
        return "none"
    src = _norm(source_text)
    if q in src:
        return "verified"
    if len(q) < 12:
        return "unverified"
    m = SequenceMatcher(None, q, src, autojunk=False).find_longest_match(0, len(q), 0, len(src))
    return "partial" if m.size >= 0.8 * len(q) else "unverified"
