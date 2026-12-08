"""Shared logic for the three source modules. Each module = how to LOAD its file + how to EXPLAIN it to the model."""
import argparse
import json
import sys
from ..field_information import FIELD_ORDER, LLM_FIELDS, FIELD_GROUPS
from ..prompt_builder import build_messages, json_schema, system_prompt, render_field_guide
from ..llm import LocalLLM, LLMError
from ..loaders import read_any
from .. import rules, evidence


class SourceModule:
    name = "base"                 # key used everywhere: user_prompt | questionnaire | transcript
    label = "Base"
    notes = ""                    # short, source-specific reading instructions given to the model
    use_aliases = False           # questionnaire only: tell the model which form labels map to which field

    # ---- 1. LOAD ---------------------------------------------------------------
    def load(self, data, filename: str = "") -> str:
        """Accepts raw text (str) or file bytes; returns plain text for the prompt."""
        if isinstance(data, str):
            return data.strip()
        return read_any(data, filename).strip()

    # ---- 2. EXTRACT ------------------------------------------------------------
    def extract(self, text: str, llm: LocalLLM, profile="compact", calls_per_source=1, progress=None) -> dict:
        result = {"source": self.name, "label": self.label, "ok": False, "error": None,
                  "fields": {k: {"value": "", "evidence": "", "evidence_status": "none"} for k in FIELD_ORDER},
                  "meta": {"calls": [], "chars": len(text), "warnings": []}}
        groups = FIELD_GROUPS if int(calls_per_source) == 3 else [LLM_FIELDS]
        errors = []
        for gi, keys in enumerate(groups, 1):
            msgs = build_messages(self.label, self.notes, text, keys, profile, self.use_aliases)
            est = sum(len(m["content"]) for m in msgs) / 3.3 + llm.max_tokens
            if est > llm.num_ctx:
                result["meta"]["warnings"].append(
                    f"Call {gi}: estimated {int(est)} tokens > context {llm.num_ctx}. Raise the model's context length "
                    "(LM Studio: model settings; Ollama: num_ctx).")
            if progress:
                progress(f"{self.label}: call {gi}/{len(groups)} ...")
            try:
                parsed, meta = llm.chat_json(msgs, json_schema(keys))
                result["meta"]["calls"].append({"fields": keys, **{k: v for k, v in meta.items()}})
            except LLMError as exc:
                errors.append(f"call {gi}: {exc}")
                result["meta"]["calls"].append({"fields": keys, "error": str(exc)})
                continue
            for k in keys:
                item = parsed.get(k, {})
                item = item if isinstance(item, dict) else {"value": str(item), "evidence": ""}
                value = rules.clean_value(k, item.get("value", ""))
                if isinstance(value, list):
                    value = "\n".join(f"- {x}" for x in value) if len(value) > 1 else (value[0] if value else "")
                quote = str(item.get("evidence", "") or "")
                status = evidence.verify(quote, text)
                if not value:
                    quote, status = "", "none"
                result["fields"][k] = {"value": value, "evidence": quote, "evidence_status": status}
        # Python-owned field: CRM
        crm = rules.scan_crm(text)
        result["fields"]["crm_contact"] = {"value": crm, "evidence": crm, "evidence_status": "verified" if crm else "none"}
        result["ok"] = not errors
        result["error"] = "; ".join(errors) or None
        return result

    # ---- standalone helpers ----------------------------------------------------
    def preview_prompt(self, text="<DOCUMENT TEXT>", profile="compact") -> str:
        m = build_messages(self.label, self.notes, text, LLM_FIELDS, profile, self.use_aliases)
        return "=== SYSTEM ===\n" + m[0]["content"] + "\n\n=== USER ===\n" + m[1]["content"]


def cli(module: SourceModule):
    ap = argparse.ArgumentParser(description=f"Run only the {module.label} module and print its JSON.")
    ap.add_argument("file", nargs="?", help="input file (txt/pdf/pptx). Omit with --show-prompt.")
    ap.add_argument("--provider", default="LM Studio")
    ap.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    ap.add_argument("--model", default="")
    ap.add_argument("--profile", default="compact", choices=["compact", "full"])
    ap.add_argument("--calls", type=int, default=1, choices=[1, 3])
    ap.add_argument("--show-prompt", action="store_true", help="print the exact prompt and exit (no model needed)")
    a = ap.parse_args()
    if a.show_prompt:
        text = module.load(open(a.file, "rb").read(), a.file) if a.file else "<DOCUMENT TEXT>"
        print(module.preview_prompt(text, a.profile))
        return
    text = module.load(open(a.file, "rb").read(), a.file)
    llm = LocalLLM(a.provider, a.base_url, a.model)
    json.dump(module.extract(text, llm, a.profile, a.calls, print), sys.stdout, indent=2, ensure_ascii=False)
