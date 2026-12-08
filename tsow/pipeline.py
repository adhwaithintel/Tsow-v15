"""Orchestration: load -> one LLM call (or 3) per source -> Python comparison -> saved JSON files."""
import json
import re
from datetime import datetime
from .config import RUNS_DIR, SOURCE_PRIORITY
from .sources import MODULES
from .compare import build_review, initial_values
from . import VERSION


def run_extraction(inputs: dict, llm, profile="compact", calls_per_source=1, progress=None, save=True) -> dict:
    """inputs: {source_name: (data, filename)} where data is str or bytes. Missing sources are skipped
    (no wasted LLM call). Returns the full run dict."""
    progress = progress or (lambda m: None)
    texts, results = {}, {}
    for name in SOURCE_PRIORITY:
        if name not in inputs or inputs[name] is None:
            continue
        data, filename = inputs[name]
        if data is None or (isinstance(data, str) and not data.strip()):
            continue
        module = MODULES[name]
        text = module.load(data, filename)
        if not text:
            results[name] = {"source": name, "label": module.label, "ok": False,
                             "error": f"No readable text in {filename or name} (scanned PDF? OCR is not included).",
                             "fields": {}, "meta": {}}
            continue
        texts[name] = text
        progress(f"Reading {module.label} ({len(text):,} characters)")
        results[name] = module.extract(text, llm, profile, calls_per_source, progress)
    ok = {k: v for k, v in results.items() if v.get("fields")}
    review = build_review(ok)
    run = {"version": VERSION, "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "model": llm.model, "profile": profile, "calls_per_source": calls_per_source,
           "sources": results, "review": review, "initial_values": initial_values(review)}
    if save:
        run["run_dir"] = str(save_run(run, texts))
    return run


def save_run(run: dict, texts: dict):
    """Writes runs/<time>_<company>/{user_prompt,questionnaire,transcript,merged}.json + input texts."""
    company = run["initial_values"].get("company_name", "") or "run"
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", company).strip("_")[:40] or "run"
    d = RUNS_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{safe}"
    d.mkdir(parents=True, exist_ok=True)
    for name, res in run["sources"].items():
        (d / f"{name}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    for name, t in texts.items():
        (d / f"{name}_input.txt").write_text(t, encoding="utf-8")
    merged = {k: {"status": v["status"], "preselect": v["preselect"],
                  "candidates": {s: c["value"] for s, c in v["candidates"].items()},
                  "rule_default": v["rule"]} for k, v in run["review"].items()}
    (d / "merged.json").write_text(json.dumps({"initial_values": run["initial_values"], "fields": merged},
                                              indent=2, ensure_ascii=False), encoding="utf-8")
    return d
