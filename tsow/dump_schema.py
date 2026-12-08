"""Writes human-readable schema/prompt files into ./schema so you can see exactly what the model is given.
Run:  python -m tsow.dump_schema"""
import json
from .config import ROOT
from .field_information import FIELD_INFORMATION, SECTIONS, LLM_FIELDS, FIELD_GROUPS
from .prompt_builder import json_schema
from .export.pdf_output import CELLS
from .sources import MODULES


def main():
    out = ROOT / "schema"
    out.mkdir(exist_ok=True)
    (out / "tsow_fields_schema.json").write_text(json.dumps({
        "fields": [{k: f[k] for k in ("key", "label", "owner", "definition", "format")} for f in FIELD_INFORMATION],
        "sections": SECTIONS,
        "pdf_template_cells_(1404x992_px_grid)": CELLS,
        "llm_call_groups_when_3_calls": FIELD_GROUPS}, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "llm_output_schema.json").write_text(json.dumps(json_schema(LLM_FIELDS), indent=2), encoding="utf-8")
    for prof in ("compact", "full"):
        for name, m in MODULES.items():
            (out / f"prompt_preview_{name}_{prof}.txt").write_text(m.preview_prompt("<DOCUMENT TEXT GOES HERE>", prof), encoding="utf-8")
    print("written to", out)


if __name__ == "__main__":
    main()
