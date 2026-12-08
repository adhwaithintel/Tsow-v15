"""All tunable settings in one place. Nothing here is a prompt; prompts live in tsow/prompts/ and tsow/field_information.py."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "runs"          # every extraction run is saved here as JSON (see README)
ASSETS = Path(__file__).resolve().parent / "assets"
PDF_TEMPLATE = ASSETS / "intel_tsow_template.pdf"
PPTX_TEMPLATE = ASSETS / "tsow_template.pptx"

# Merge priority when several sources disagree: first one wins as the *pre-selected* value.
# The human can always click another source in the UI.
SOURCE_PRIORITY = ["user_prompt", "questionnaire", "transcript"]
SOURCE_LABELS = {
    "user_prompt": "User prompt",
    "questionnaire": "Questionnaire",
    "transcript": "Transcript",
}

# Provider presets (sidebar). LM Studio and Ollama are both fully local.
PROVIDERS = {
    "LM Studio": {"kind": "openai", "base_url": "http://127.0.0.1:1234/v1"},
    "Ollama": {"kind": "ollama", "base_url": "http://127.0.0.1:11434"},
}

# Model-size profiles. "compact" = short field guide (3B/7B). "full" = richer guide (14B/70B).
PROFILES = {
    "3B-7B (compact guide)": "compact",
    "14B-70B (full guide)": "full",
}

# Python-owned rules
CRM_OWNER = "python"             # CRM ID is found by regex, never asked from the LLM
