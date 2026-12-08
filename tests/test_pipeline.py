import sys, pathlib, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
from fake_server import make_app, serve
from tsow.llm import LocalLLM
from tsow.pipeline import run_extraction
from tsow import rules, evidence
from tsow.loaders import read_pptx

NOTA = pathlib.Path(__file__).parent / "nota_questionnaire.pptx"

def test_rules():
    assert rules.clean_value("model_optimizations", "INT8 and fp16, int 4") == "INT8, FP16, INT4"
    assert rules.clean_value("intel_software_stack", "PyTorch, OpenVINO, CUDA") == "OpenVINO"
    assert rules.clean_value("intel_target_hardware", "Nvidia RTX\nIntel Xeon 6") == "Intel Xeon 6"
    assert rules.clean_value("dependencies", ["Co-development"]) == ["Co-development"]
    assert rules.clean_value("dependencies", ["Could consider co-led optimization"]) == []
    assert rules.clean_value("dependencies", ["Client benchmark scripts are required"]) == ["Availability of client benchmark scripts"]
    assert rules.clean_value("bu", "Edge & On-premises") == "Edge"
    assert rules.clean_value("company_name", "N/A") == ""
    assert rules.scan_crm("x 003Ho00000bH9iDIAS y") == "003Ho00000bH9iDIAS"
    assert rules.scan_crm("no id here 1234") == ""

def test_defaults():
    d = rules.derive_defaults({"ai_workload": "CV, VLM", "intel_target_hardware": "Intel Xeon 6 + Arc Pro B70", "models": "Qwen3-VL-8B"})
    assert d["model_optimizations"]["value"] == "INT4, INT8, FP16, FP32"       # CV wins over Xeon
    assert d["intel_software_stack"]["value"] == "LLM-Scaler"
    d = rules.derive_defaults({"ai_workload": "LLM", "intel_target_hardware": "Intel Core Ultra X7 358H", "models": "3B"})
    assert d["intel_software_stack"]["value"] == "OpenVINO" and d["model_optimizations"]["value"] == "INT8, FP16, FP32"
    d = rules.derive_defaults({"ai_workload": "LLM", "models": "Llama 70B"})
    assert d["model_optimizations"]["value"] == "INT8, FP16, FP32"  # no unapproved 30B threshold
    assert "model_optimizations" not in rules.derive_defaults({"model_optimizations": "FP16", "ai_workload": "CV"})

def test_evidence():
    assert evidence.verify("Ubuntu  24.04 LTS", "OS: ubuntu 24.04 lts\nx") == "verified"
    assert evidence.verify("completely invented sentence here", "OS: Ubuntu") == "unverified"

def test_loader():
    t = read_pptx(NOTA.read_bytes())
    assert "Hardware: [Training]" in t and "Qwen3-VL-8B" in t

def _run(kind, base, **kw):
    llm = LocalLLM(kind, base, "fake-model", num_ctx=32768)
    return run_extraction({"questionnaire": (NOTA.read_bytes(), "q.pptx"),
                           "transcript": ("Rajeev Azhuvath TSE\nSang Ho Lee: Co-development. latency < 50 ms.\nYOLOv9 on-premises\nUbuntu 24.04 LTS", "t.txt"),
                           "user_prompt": ("", "")}, llm, save=False, **kw)

def test_openai_flow_and_rules():
    app = make_app(); serve(app, 5101)
    run = _run("LM Studio", "http://127.0.0.1:5101/v1")
    assert set(run["sources"]) == {"questionnaire", "transcript"}          # empty prompt -> no call
    assert len(app.calls) == 2 and app.calls[0]["response_format"]["json_schema"]["strict"] is True
    q = run["sources"]["questionnaire"]["fields"]
    assert q["intel_software_stack"]["value"] == "OpenVINO"                 # non-Intel removed
    assert q["intel_target_hardware"]["value"] == "Intel Xeon 6 (GNR) - proposed"  # NVIDIA removed
    assert q["model_optimizations"]["value"] == ""                          # N/A removed
    assert run["sources"]["transcript"]["fields"]["dependencies"]["value"] == ""   # ambiguous "co-led" is not automatically treated as Co-development
    assert q["company_name"]["evidence_status"] == "verified"
    assert run["review"]["model_optimizations"]["status"] in ("rule default", "missing")
    assert run["review"]["model_optimizations"]["rule"]["value"] == "INT4, INT8, FP16, FP32"
    assert run["initial_values"]["company_name"] == "Nota AI"

def test_three_calls_and_fallback():
    app = make_app(reject_schema=True); serve(app, 5102)
    run = _run("LM Studio", "http://127.0.0.1:5102/v1", calls_per_source=3)
    assert run["sources"]["questionnaire"]["ok"]
    assert sum(1 for c in app.calls if "response_format" not in c) >= 6      # retried without schema

def test_ollama_and_bad_quote():
    app = make_app(hallucinate_quote=True); serve(app, 5103)
    run = _run("Ollama", "http://127.0.0.1:5103")
    assert app.calls[0]["options"]["num_ctx"] == 32768 and "format" in app.calls[0]
    assert run["sources"]["questionnaire"]["fields"]["os"]["evidence_status"] == "unverified"
