"""Intel TSOW Generator V15 - Streamlit UI.  Run:  streamlit run app.py"""
import json
import re
import logging
from datetime import datetime
import streamlit as st

from tsow import VERSION
from tsow.config import PROVIDERS, PROFILES, SOURCE_LABELS, SOURCE_PRIORITY, RUNS_DIR
from tsow.field_information import BY_KEY, SECTIONS, FIELD_ORDER
from tsow.llm import LocalLLM, LLMError
from tsow.pipeline import run_extraction
from tsow.export.pptx_output import create_tsow_pptx
from tsow.export.pdf_output import create_tsow_pdf, get_export_diagnostics
from tsow.loaders import read_any

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
st.set_page_config(page_title=f"Intel TSOW Generator V{VERSION}", page_icon="📄", layout="wide")
st.session_state.setdefault("run", None)

BADGE = {"verified": "✅ quote found in source", "partial": "🟡 quote partly found", "unverified": "❌ quote NOT found - check",
         "none": "no quote"}
STATUS = {"agree": "🟢 sources agree", "single": "🔵 one source", "conflict": "🟠 sources differ - choose",
          "missing": "⚪ no value", "rule default": "🟣 rule default"}


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Model server")
    provider = st.selectbox("Provider", list(PROVIDERS), index=0)
    base_url = st.text_input("Base URL", PROVIDERS[provider]["base_url"], key=f"url_{provider}")
    api_key = st.text_input("API key (LM Studio ignores it)", "lm-studio", type="password")
    st.session_state.setdefault("model_choices", [])
    model = st.text_input("Model ID (exact)", "qwen2.5-3b-instruct")
    if st.session_state["model_choices"]:
        picked = st.selectbox("Models found on server", st.session_state["model_choices"])
        model = picked or model
    if st.button("Test connection / list models"):
        try:
            st.session_state["model_choices"] = LocalLLM(provider, base_url, "", api_key).list_models()
            st.success(f"Connected. {len(st.session_state['model_choices'])} model(s) found.")
        except LLMError as exc:
            st.error(str(exc))
    st.header("Extraction settings")
    profile_label = st.selectbox("Model size / prompt detail", list(PROFILES), index=0,
                                 help="Compact = shorter field guide for 3B/7B. Full = adds 'leave out' lists and style examples for 14B+.")
    calls_per_source = st.radio("LLM calls per source", [1, 3], horizontal=True,
                                help="1 = all 16 fields in one call. 3 = fields in 3 groups (slower; use only if the model struggles with the full response).")
    temperature = st.slider("Temperature", 0.0, 0.5, 0.0, 0.05)
    max_tokens = st.number_input("Max output tokens per call", 800, 8000, 3000, 250)
    num_ctx = st.number_input("Model context length (tokens)", 4096, 131072, 16384, 1024,
                              help="Must match what the model is loaded with in LM Studio / Ollama. A whole transcript needs about 12k+.")
    st.caption("Priority for the pre-selected value: " + " > ".join(SOURCE_LABELS[s] for s in SOURCE_PRIORITY))

st.title("Technical Statement of Work Generator")
st.caption(f"V{VERSION} · three independent extraction modules · Python comparison · human review · PPTX / PDF export")

# ------------------------------------------------------------------ inputs
c1, c2, c3 = st.columns(3)
with c1:
    prompt_text = st.text_area("1. User prompt", height=170, placeholder="Latest decisions, corrections, context (optional)...")
    prompt_file = st.file_uploader("...or upload it (txt / md / pdf)", type=["txt", "md", "pdf"], key="up_prompt")
with c2:
    q_file = st.file_uploader("2. Technical questionnaire (PDF or PPTX)", type=["pdf", "pptx"], key="up_q")
with c3:
    t_file = st.file_uploader("3. Meeting transcript (TXT or PDF)", type=["txt", "pdf"], key="up_t")
    st.caption("Sent to the model as one whole document. Skipped sources cost no LLM call.")

if st.button("Extract TSOW fields", type="primary", use_container_width=True):
    inputs = {}
    user_text = prompt_text.strip()
    if prompt_file is not None:
        user_text = (user_text + "\n\n" + read_any(prompt_file.getvalue(), prompt_file.name)).strip()
    if user_text:
        inputs["user_prompt"] = (user_text, "user_prompt.txt")
    if q_file is not None:
        inputs["questionnaire"] = (q_file.getvalue(), q_file.name)
    if t_file is not None:
        inputs["transcript"] = (t_file.getvalue(), t_file.name)
    if not inputs:
        st.error("Provide at least one source.")
        st.stop()
    if not model.strip():
        st.error("Enter the model ID in the sidebar.")
        st.stop()
    llm = LocalLLM(provider, base_url, model.strip(), api_key, temperature, int(max_tokens), int(num_ctx))
    status = st.empty()
    try:
        with st.spinner("Extracting... (a 3B model on CPU can take a few minutes per source)"):
            run = run_extraction(inputs, llm, PROFILES[profile_label], int(calls_per_source),
                                 progress=lambda m: status.info(m))
        status.empty()
    except Exception as exc:
        st.error(f"Extraction failed: {type(exc).__name__}: {exc}")
        st.stop()
    # push pre-selected values into the editable boxes BEFORE those widgets are created in this run
    for key in FIELD_ORDER:
        st.session_state[f"final_{key}"] = run["initial_values"].get(key, "")
        st.session_state[f"choice_{key}"] = run["review"][key]["preselect"] or ""
    st.session_state["run"] = run

run = st.session_state.get("run")
if not run:
    st.info("Add at least one source and click **Extract**. Start the model server (LM Studio or Ollama) first.")
    st.stop()


# ------------------------------------------------------------------ review
def pick(key, source, value):
    st.session_state[f"final_{key}"] = value
    st.session_state[f"choice_{key}"] = source


for name, res in run["sources"].items():
    if res.get("error"):
        st.warning(f"{SOURCE_LABELS.get(name, name)}: {res['error']}")
    for w in res.get("meta", {}).get("warnings", []):
        st.warning(f"{SOURCE_LABELS.get(name, name)}: {w}")
if run.get("run_dir"):
    st.caption(f"Raw JSON for each module was saved to: {run['run_dir']}")

st.header("Review and choose")
st.caption("For every field, click **Use this** under the source you trust. The chosen text lands in the box below, where you can still edit it. "
           "Pre-selection follows the priority in the sidebar.")
for section, keys in SECTIONS.items():
    st.subheader(section)
    for key in keys:
        info, rev = BY_KEY[key], run["review"][key]
        st.markdown(f"**{info['label']}**  ·  {STATUS.get(rev['status'], rev['status'])}")
        cols = st.columns(3)
        for col, src in zip(cols, SOURCE_PRIORITY):
            with col:
                cand = rev["candidates"].get(src)
                st.caption(SOURCE_LABELS[src])
                if src not in run["sources"]:
                    st.text("(not provided)")
                elif cand:
                    st.text(cand["value"])
                else:
                    st.text("-")
                selected = st.session_state.get(f"choice_{key}") == src
                st.button("✅ Selected" if selected else "Use this", key=f"btn_{key}_{src}", on_click=pick,
                          args=(key, src, cand["value"] if cand else ""), disabled=not cand, use_container_width=True)
        extra = st.columns(2)
        with extra[0]:
            if rev["rule"]:
                st.caption(f"{rev['rule']['reason']}: {rev['rule']['value']}")
                st.button("Use rule default", key=f"btn_{key}_rule", on_click=pick,
                          args=(key, "rule", rev["rule"]["value"]))
        with extra[1]:
            if rev["combined"]:
                st.button("Combine all sources", key=f"btn_{key}_comb", on_click=pick,
                          args=(key, "combined", rev["combined"]))
        st.text_area("Final value (editable)", key=f"final_{key}", height=100 if key not in ("value_proposition", "success_criteria") else 150,
                     label_visibility="collapsed")
        if key == "crm_contact" and not st.session_state.get(f"final_{key}"):
            st.caption("No Salesforce Contact ID found in the sources. Paste it manually (Contact IDs normally start with 003).")
        with st.expander("Evidence"):
            any_ev = False
            for src, cand in rev["candidates"].items():
                any_ev = True
                st.caption(f"{SOURCE_LABELS[src]} · {BADGE.get(cand['evidence_status'], '')}")
                st.write(f"> {cand['evidence']}" if cand["evidence"] else "_no quote returned_")
            if not any_ev:
                st.caption("No source produced a value for this field.")
        st.divider()

# ------------------------------------------------------------------ export
values = {k: (st.session_state.get(f"final_{k}") or "").strip() for k in FIELD_ORDER}
filled = sum(bool(v) for v in values.values())
st.header("Download")
m1, m2 = st.columns(2)
m1.metric("Fields with a value", f"{filled}/17")
m2.metric("Empty fields", 17 - filled)
company = re.sub(r"[^A-Za-z0-9_-]+", "_", values.get("company_name") or "Client").strip("_") or "Client"
base = f"{company}_TSOW"
b1, b2, b3 = st.columns(3)
try:
    pptx_bytes = create_tsow_pptx(values, title=f"{company} - TSOW")
    b1.download_button("Download PPTX (editable)", pptx_bytes, f"{base}.pptx",
                       "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                       use_container_width=True, type="primary")
except Exception as exc:
    b1.error(f"PPTX failed: {exc}")
try:
    export_fields = {k: {"final_value": v} for k, v in values.items()}
    b2.download_button("Download PDF", create_tsow_pdf(export_fields, title=f"{company} - TSOW"), f"{base}.pdf",
                       "application/pdf", use_container_width=True, type="primary")
    for item in get_export_diagnostics(export_fields)["overflow"]:
        st.warning(f"PDF: '{BY_KEY[item['field']]['label']}' is too long for its cell - shorten it.")
except Exception as exc:
    b2.error(f"PDF failed: {exc}")
b3.download_button("Download final JSON", json.dumps({"generated_at": datetime.now().isoformat(timespec='seconds'),
                   "values": values}, indent=2, ensure_ascii=False).encode("utf-8"), f"{base}.json",
                   "application/json", use_container_width=True)

with st.expander("Diagnostics (model calls, raw responses)"):
    for name, res in run["sources"].items():
        st.markdown(f"**{SOURCE_LABELS.get(name, name)}** · ok={res.get('ok')}")
        for call in res.get("meta", {}).get("calls", []):
            st.caption(f"{call.get('latency_seconds', '?')} s · schema enforced: {call.get('schema_enforced')} · finish: {call.get('finish_reason')}"
                       + (f" · ERROR {call['error']}" if call.get("error") else ""))
            st.code(call.get("raw_response", ""), language="json")
