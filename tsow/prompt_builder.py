"""Builds the messages and JSON schema sent to the model. Pure functions, no network."""
from pathlib import Path
import json
from .field_information import BY_KEY, LLM_FIELDS, ARRAY_FIELDS

SYSTEM_PROMPT_PATH = Path(__file__).parent / "prompts" / "system_prompt.txt"


def system_prompt() -> str:
    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()


def render_field_guide(keys, profile="compact", use_aliases=False) -> str:
    """Compact: definition + rules + format.  Full: also avoid-list, example and (optionally) aliases."""
    out = []
    for k in keys:
        f = BY_KEY[k]
        lines = [f'"{k}" ({f["label"]}): {f["definition"]}']
        lines += [f"  - {r}" for r in f["rules"]]
        lines.append(f'  Format: {f["format"]}')
        if profile == "full":
            if f["avoid"]:
                lines.append("  Leave out: " + "; ".join(f["avoid"]))
            lines.append("  Style example (fictional, do not copy): " + f["example"].replace("\n", " / "))
        if use_aliases and f["aliases"]:
            lines.append("  Form labels that mean this field: " + ", ".join(f["aliases"]))
        out.append("\n".join(lines))
    return "\n\n".join(out)


def json_schema(keys) -> dict:
    """Each field is an object; multi-item values are arrays and single values are strings."""
    properties = {}
    for key in keys:
        value_schema = {"type": "array", "items": {"type": "string"}} if key in ARRAY_FIELDS else {"type": "string"}
        properties[key] = {
            "type": "object",
            "properties": {"value": value_schema, "evidence": {"type": "string"}},
            "required": ["value", "evidence"],
            "additionalProperties": False,
        }
    return {"type": "object", "properties": properties, "required": list(keys), "additionalProperties": False}


def few_shot_examples(source_label: str) -> str:
    label = source_label.casefold()
    if "questionnaire" in label:
        example = {"company_name": {"value": "Northstar Vision Ltd.", "evidence": "Company: Northstar Vision Ltd."},
                   "product_name": {"value": "RoadSight", "evidence": "Product: RoadSight"},
                   "use_case": {"value": ["Road incident detection", "Vehicle classification"], "evidence": "Use cases: road incident detection and vehicle classification."}}
    elif "transcript" in label or "meeting" in label:
        example = {"intel_target_hardware": {"value": ["Intel Xeon 6 - proposed"], "evidence": "We could evaluate Intel Xeon 6 for this workload."},
                   "success_criteria": {"value": ["Evaluate whether p95 latency can be reduced below 80 ms"], "evidence": "We should evaluate whether p95 latency can be reduced below 80 ms."},
                   "dependencies": {"value": [], "evidence": ""}}
    else:
        example = {"company_name": {"value": "Northstar Vision Ltd.", "evidence": "The partner is Northstar Vision Ltd."},
                   "value_proposition": {"value": "The engagement could improve on-premises video analytics performance.", "evidence": "We want to improve video analytics performance on-premises."},
                   "product_name": {"value": "", "evidence": ""}}
    return ("SOURCE-TYPE EXAMPLE (fictional, partial excerpt to demonstrate extraction and JSON shape; never copy facts. "
            "The actual response must still contain EVERY requested field key):\n"
            + json.dumps(example, ensure_ascii=False, indent=2))


def build_messages(source_label: str, source_notes: str, document: str, keys=None,
                   profile="compact", use_aliases=False):
    keys = list(keys or LLM_FIELDS)
    user = (
        f"SOURCE TYPE: {source_label}\n{source_notes.strip()}\n\n"
        f"FIELD GUIDE\n{render_field_guide(keys, profile, use_aliases)}\n\n"
        f"{few_shot_examples(source_label)}\n\n"
        f"DOCUMENT START\n{document.strip()}\nDOCUMENT END\n\n"
        f"Return the JSON object with exactly these keys, in this order: {', '.join(keys)}. "
        'Each key holds {"value": <string or array as specified>, "evidence": "optional exact quote or empty string"}. JSON only.'
    )
    return [{"role": "system", "content": system_prompt()}, {"role": "user", "content": user}]
