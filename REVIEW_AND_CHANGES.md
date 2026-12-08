# Review of system_prompt_v3 + field_information_v3 -> v4

## A. What was redundant (removed)
| # | Where | Redundancy |
|---|-------|-----------|
| 1 | system prompt "APPROVED FIELD RULES" | BU, Intel Software Stack, Model Optimizations and Dependencies rules were written **three times**: system prompt, `matching_guidance`, `special_cases`. Now once, in `field_information.py`. |
| 2 | system prompt "FINAL VALIDATION" | A model cannot run a checklist on itself. Replaced by schema-constrained decoding + Python validation. |
| 3 | system prompt "OUTPUT CONTRACT" | Listed the 17 keys again. The JSON schema now does this. |
| 4 | system prompt "OUTPUT LENGTH AND FORMATTING" | Repeated per-field `answer_format` / `expected_length`. Kept only a one-line `format` per field. |
| 5 | system prompt principles 5 and 6 | Repeat the field rules. Merged into one short "keep fields separate" rule. |
| 6 | field file docstring | Research notes about Tiger/Zensar/etc. They are noise to a model. |
| 7 | `description` + `matching_guidance` + `include` + `exclude` + `special_cases` | Five overlapping fields. Now: `definition`, `rules`, `avoid` (full profile only), `format`, `example`. |
| 8 | `expected_length` + `answer_format` | Same information. Merged into `format`. |
| 9 | `PARENT_SECTIONS`, `OUTPUT_SCHEMA`, `FORMATTING_EXAMPLES`, the `RuntimeError` guard | Code concerns, not model instructions. Moved to code (`SECTIONS`, `json_schema()`). |
| 10 | `alternate_names` for every call | Only useful for the questionnaire (form labels). Now sent only in that module. |
| 11 | Examples naming real clients (Tiger, Nota, "Shantanu (IEM)", ...) | Small models copy them into the output. Replaced by fictional "Acme" examples (full profile only). |

## B. Every change made
1. **Output contract**: each field is now `{"evidence": "...", "value": "..."}` (evidence first, so the model quotes before answering). Python checks the quote exists in the source.
2. **Constrained decoding**: JSON schema is sent to LM Studio / Ollama so the reply cannot be malformed JSON.
3. **Negative rules reduced / made positive** ("Do not ..." x12 -> short imperative rules). Small Qwen models follow short positive rules better.
4. **Document goes last, instruction repeated after it** (small models forget the start of long prompts).
5. **Source-type notes** (3-4 sentences) added per module: how to read a form / transcript / instruction.
6. **Two profiles**: `compact` (3B/7B) and `full` (14B/70B, adds "leave out" lists + style examples).
7. **CRM removed from the LLM** and found by Python regex (a 3B model invents IDs).
8. **Defaults moved to Python** (`rules.py`): Model Optimizations precision defaults and Intel Software Stack fallbacks. Applied after merging, shown in the UI as a separate "rule default" choice, never silently mixed into a source column.
9. **CV beats Xeon** for precision defaults (your decision): CV in workload -> INT4, INT8, FP16, FP32; else very large model (>=30B, configurable) or Xeon -> INT4, INT8; else LLM/VLM/GenAI/NLP -> INT8, FP16, FP32.
10. **Python guards on every returned value**: "N/A"/"not provided" -> empty; non-Intel software dropped (PyTorch, CUDA, TensorRT, ONNX, vLLM, Docker...); non-Intel hardware lines dropped (so NVIDIA never becomes the Intel target); precision field keeps only INT*/FP*/BF16-type tokens; Dependencies keeps only the four approved categories and maps "co-led" -> "Co-development"; BU normalised to Cloud / Edge / Cloud, Edge.
11. **Field wording tightened** (e.g. Intel Software Stack and Model Optimizations now say "leave empty if none", because Python adds the defaults).
12. `use_case`/`models`/etc. keep your rules unchanged (status words, exact operators, one-selected-use-case rule, NLP vs LLM rule).

## C. Your questions
**Should the model return evidence?** Yes, it works and it is cheap *if* it is short (<=25 words) and Python verifies it. The UI shows: quote found / partly found / NOT found. A "not found" quote means the model made it up - a strong warning signal. Evidence is allowed to be empty for derived values (e.g. BU inferred).

**Source type - do I need it in the prompt?** The JSON already carries the source name because *Python* knows which call it made (`user_prompt.json`, `questionnaire.json`, `transcript.json`). The model does not need to output it. But a short *reading hint* per source IS worth including (a form, a dialogue and an instruction behave differently) - that is the `notes` text in each module.

**What is constrained decoding?** The server limits which tokens the model may sample so the output can only match your JSON schema. LM Studio: `response_format = json_schema` (done in `llm.py`). Ollama: the `format` field with the schema (done in `llm.py`). If a server rejects it, the code retries once without it and parses tolerantly.

**LM Studio vs Ollama**: both supported from the sidebar. Ollama uses its native API so `num_ctx` is set per request (Ollama's default 2048-token context silently cuts a transcript - the app always sends your context setting).

**Context**: the Tiger transcript is ~9,200 tokens; plus ~2,200 prompt plus ~2,000 output = ~13.5k. Load the model with >=16k context.

**txt or py?** System prompt = `.txt` (plain text, read at runtime). Field information = `.py` (structured data; also builds the schema and UI). Code renders a compact text guide from it - you never paste the .py into the model.

**Examples**: none of the real company examples are in the prompt. Add examples only if quality is poor; see "Where examples would go" in README.

**PPTX or PDF?** PPTX is the primary export (real editable tables, since humans edit these TSOWs afterwards). PDF overlays your Intel PDF template exactly and is better for sending.
