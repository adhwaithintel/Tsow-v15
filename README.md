# Intel TSOW Generator V15

## Run with LM Studio
1. Install Python 3.10+ (3.11 recommended) and install dependencies: `pip install -r requirements.txt`.
2. Open LM Studio, load your Qwen instruct model, set its context length to at least 16,384 tokens (higher if your transcript is long), then start the local server.
3. Keep the default OpenAI-compatible server URL: `http://127.0.0.1:1234/v1`.
4. Run `streamlit run app.py` (Windows: double-click `run_app.bat`).
5. In the app, use provider **LM Studio**, enter the exact model ID shown by LM Studio, and test the connection. Start with the compact guide and one LLM call per source.

## How the 17 fields are extracted
There are three independent source modules: User Prompt, Questionnaire and Transcript. For each source you provide, the app extracts the text and makes one LLM request by default. Each request gets the same system instructions, the definitions for the 16 LLM-owned fields, and one short fictional example tailored to that source type. Only that source's text is included in the request. The model returns a JSON object containing all 16 requested fields. Each field has `value` and `evidence`; evidence may be an exact short quote or an empty string.

Multi-item values use JSON arrays (contacts, use cases, workload categories, software, models, precision formats, target hardware, metrics, success criteria and dependencies). Single-value fields use strings. The 17th field, CRM Contact, is Python-owned: the app scans the raw source text for a Salesforce Contact ID (003 prefix) or Contact URL. It is not requested from the LLM.

## What Python does after extraction
- **Evidence check:** checks whether the optional quote appears in the original source. It labels it verified, partial, unverified or none. This checks the quote, not whether the extracted value is semantically correct.
- **Field cleaning:** trims empty placeholders, normalises list formatting, removes obvious non-Intel software from the Intel Software Stack field, filters non-Intel hardware from Intel Target Hardware, and normalises precision labels.
- **Dependencies:** maps only explicitly stated approved ownership/availability items to the approved labels. It should not infer a dependency from a bare mention of a script, VM or hardware.
- **Defaults:** only after comparing source results, Python can apply the approved Model Optimizations and Intel Software Stack defaults when those fields are empty. CV takes priority over Xeon for optimization defaults. No arbitrary 30B threshold is used.
- **Comparison/review:** Python displays the source candidates side by side, marks agreement/conflict, and preselects according to the configured order (User Prompt > Questionnaire > Transcript). You can choose a different source or edit the final value manually. This preselection is a convenience, not a guarantee that the first source is factually correct.
- **Export:** the final reviewed values populate the existing editable PPTX and PDF templates.

## 17 fields
1. Company Name
2. Product Name
3. BU
4. Intel Contact
5. ISV Contact
6. CRM Contact (Python)
7. Value Proposition
8. Use Case
9. AI Workload
10. Intel Software Stack
11. Models
12. Model Optimizations
13. OS
14. Intel Target Hardware
15. Performance Metrics
16. Success Criteria
17. Dependencies

## Important limitations / review points
- The LLM is doing semantic extraction; Python cleaning is deterministic but cannot reliably correct a misunderstood sentence. Always review conflicts, proposed-vs-confirmed status, and contact affiliations.
- CRM extraction currently assumes the field means a Salesforce **Contact** record (003 prefix). If your CRM field actually means Opportunity ID, this regex must be changed to the 006 prefix and Opportunity URL.
- The 30B parameter threshold was intentionally removed because it was not an approved rule. A model should only be treated as “very large” when the source explicitly identifies it that way; otherwise the Xeon fallback can still apply.
- The app's source-priority preselection remains configured as User Prompt > Questionnaire > Transcript. Review it before treating it as a final business policy.
- `calls_per_source=3` is still available as an optional setting, but start with one call per source. It makes three calls for each supplied source and is not required for the default workflow.

## Files to edit
- `tsow/prompts/system_prompt.txt`: global extraction instructions.
- `tsow/field_information.py`: all 17 field definitions and field-specific rules.
- `tsow/prompt_builder.py`: prompt construction, JSON schema and three source-specific few-shot examples.
- `tsow/rules.py`: Python cleaning, CRM detection and approved defaults.

## Validation
The code was syntax-compiled and core smoke checks were run for JSON schema shape, prompt examples, CRM Contact ID detection and dependency normalisation. The full pytest suite could not be collected in the build environment because Flask was not installed there. Real Qwen output and Streamlit browser operation still need to be tested in your LM Studio environment.
