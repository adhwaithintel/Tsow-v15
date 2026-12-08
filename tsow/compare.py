"""Python comparison of the three source results -> one review structure for the UI and the exporters."""
import re
from difflib import SequenceMatcher
from .config import SOURCE_PRIORITY
from .field_information import FIELD_ORDER
from . import rules


def _norm(v: str) -> str:
    return re.sub(r"[\W_]+", " ", str(v or "")).casefold().strip()


def similar(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    return 1.0 if a == b else SequenceMatcher(None, a, b).ratio()


def combine(values) -> str:
    """Union of lines across sources, de-duplicated (used by the 'Combine' button)."""
    lines = []
    for v in values:
        for ln in str(v or "").split("\n"):
            ln = re.sub(r"^[\-\*•]\s*", "", ln).strip()
            if ln:
                lines.append(ln)
    uniq, seen = [], set()
    for ln in lines:
        k = _norm(ln)
        if k and k not in seen and not any(k in s for s in seen if len(s) > len(k) + 3):
            seen.add(k)
            uniq.append(ln)
    return "\n".join(f"- {x}" for x in uniq) if len(uniq) > 1 else (uniq[0] if uniq else "")


def build_review(results: dict) -> dict:
    """results: {source_name: SourceResult}. Returns {field: {candidates, rule, status, preselect, combined}}."""
    review = {}
    best = {}
    for key in FIELD_ORDER:
        cands = {}
        for src in SOURCE_PRIORITY:
            r = results.get(src)
            if r and r["fields"].get(key, {}).get("value"):
                cands[src] = r["fields"][key]
        vals = [c["value"] for c in cands.values()]
        if not vals:
            status = "missing"
        elif len(vals) == 1:
            status = "single"
        elif all(similar(vals[0], v) >= 0.85 for v in vals[1:]):
            status = "agree"
        else:
            status = "conflict"
        pre = next((s for s in SOURCE_PRIORITY if s in cands), None)
        review[key] = {"candidates": cands, "rule": None, "status": status, "preselect": pre,
                       "combined": combine(vals) if len(vals) > 1 else ""}
        best[key] = cands[pre]["value"] if pre else ""
    for key, d in rules.derive_defaults(best).items():
        review[key]["rule"] = d
        if review[key]["preselect"] is None:
            review[key]["preselect"] = "rule"
            review[key]["status"] = "rule default"
    return review


def initial_values(review: dict) -> dict:
    out = {}
    for k, r in review.items():
        p = r["preselect"]
        out[k] = r["rule"]["value"] if p == "rule" else (r["candidates"][p]["value"] if p else "")
    return out
