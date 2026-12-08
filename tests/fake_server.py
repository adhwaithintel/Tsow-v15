"""Tiny fake LM Studio / Ollama server for offline tests. Echoes canned answers with REAL quotes taken from the document."""
import json, re, threading
from flask import Flask, request, jsonify

CANNED = {  # key: (keyword to quote, value)
    "company_name": ("Nota", "Nota AI"), "product_name": ("Nota Vision Agent", "Nota Vision Agent"),
    "bu": ("on-premises", "Edge"), "intel_contact": ("Rajeev", "Rajeev Azhuvath (TSE)"),
    "isv_contact": ("Sang Ho Lee", "Sang Ho Lee"), "value_proposition": ("reducing manual monitoring", "Reduces manual monitoring."),
    "use_case": ("traffic monitoring", ["Traffic monitoring", "Incident detection"]), "ai_workload": ("Computer Vision", ["CV", "VLM"]),
    "intel_software_stack": ("PyTorch", ["PyTorch", "ONNX", "OpenVINO", "CUDA"]), "models": ("YOLOv9", ["CV: YOLOv9", "VLM: Qwen3-VL-8B"]),
    "model_optimizations": ("INT8", []), "os": ("Ubuntu 24.04 LTS", "Ubuntu 24.04 LTS"),
    "intel_target_hardware": ("Nvidia RTX", ["Nvidia RTX Series", "Intel Xeon 6 (GNR) - proposed"]),
    "performance_metrics": ("latency", ["Inference latency", "Accuracy"]), "success_criteria": ("< 50 ms", ["< 50 ms per frame"]),
    "dependencies": ("Co-development", ["Co-development"]),
}

def make_app(reject_schema=False, hallucinate_quote=False):
    app = Flask(__name__)
    app.calls = []
    def answer(msgs, schema):
        user = msgs[-1]["content"]
        doc = user.split("DOCUMENT START",1)[1].split("DOCUMENT END")[0] if "DOCUMENT START" in user else ""
        out = {}
        for k in schema["properties"]:
            kw, val = CANNED[k]
            m = re.search(r"[^\n]*" + re.escape(kw) + r"[^\n]*", doc, re.I)
            quote = m.group(0)[:120] if m else ""
            if hallucinate_quote and k == "os":
                quote = "this sentence is not in the document at all"
            value_type = schema.get("properties", {}).get(k, {}).get("properties", {}).get("value", {}).get("type")
            empty = [] if value_type == "array" else ""
            out[k] = {"evidence": quote, "value": val if m else empty}
        return json.dumps(out)
    @app.post("/v1/chat/completions")
    def oai():
        b = request.get_json(); app.calls.append(b)
        rf = b.get("response_format")
        if rf and reject_schema:
            return jsonify({"error": "response_format json_schema not supported"}), 400
        schema = rf["json_schema"]["schema"] if rf else {"properties": {k: 1 for k in CANNED}}
        return jsonify({"choices": [{"message": {"content": answer(b["messages"], schema)}, "finish_reason": "stop"}]})
    @app.post("/api/chat")
    def ollama():
        b = request.get_json(); app.calls.append(b)
        return jsonify({"message": {"content": answer(b["messages"], b["format"])}, "done_reason": "stop"})
    @app.get("/v1/models")
    def models(): return jsonify({"data": [{"id": "fake-model"}]})
    @app.get("/api/tags")
    def tags(): return jsonify({"models": [{"name": "fake:latest"}]})
    return app

def serve(app, port):
    t = threading.Thread(target=lambda: app.run(port=port, use_reloader=False), daemon=True); t.start()
    import time; time.sleep(0.8)
