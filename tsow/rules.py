"""Deterministic (Python) rules. These replace prompt instructions that small models follow unreliably.

Two stages:
  clean_value()      - applied to every value a model returns (per source): strips junk, enforces field rules.
  derive_defaults()  - applied once after merging: approved fallbacks for Model Optimizations and Intel Software Stack.
  scan_crm()         - finds the Salesforce opportunity ID/URL directly in the raw source text.
"""
import re

EMPTY_WORDS = {"n/a", "na", "none", "null", "nil", "unknown", "not provided", "not mentioned", "not specified",
               "not stated", "not available", "tbd", "-", "--", "—"}


def _lines(value: str):
    return [ln.strip() for ln in str(value or "").replace("\r", "").split("\n") if ln.strip()]


def _bullet(ln: str) -> str:
    return re.sub(r"^[\-\*•·]+\s*", "", ln).strip()


def _dedupe(items):
    seen, out = set(), []
    for i in items:
        k = re.sub(r"\W+", "", i).casefold()
        if k and k not in seen:
            seen.add(k)
            out.append(i)
    return out


# ------------------------------------------------------------------ CRM (Python-owned)
SFDC_URL = re.compile(r"https?://[^\s\"'<>]*(?:salesforce|force)\.com[^\s\"'<>]*(?:/Contact/|/lightning/r/Contact/)([A-Za-z0-9]{15,18})[^\s\"'<>]*", re.I)
SFDC_ID = re.compile(r"(?<![A-Za-z0-9])(003[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?)(?![A-Za-z0-9])")


def scan_crm(text: str) -> str:
    """Salesforce Contact URL first, else a Contact ID starting with 003 (15/18 chars). Empty if none."""
    m = SFDC_URL.search(text or "")
    if m:
        return m.group(0).rstrip(".,;)")
    m = SFDC_ID.search(text or "")
    return m.group(1) if m else ""


# ------------------------------------------------------------------ per-field cleaners
NON_INTEL_SOFTWARE = {"pytorch", "torch", "onnx", "onnxruntime", "onnx runtime", "tensorrt", "cuda", "cudnn",
                      "deepstream", "vllm", "docker", "tensorflow", "triton", "nvidia triton", "tensorrt-llm",
                      "huggingface", "hugging face", "transformers", "kubernetes", "python", "sglang", "llama.cpp",
                      "ollama", "nccl", "rocm", "jetpack"}
INTEL_HW_WORDS = re.compile(r"intel|xeon|core\s*ultra|core\s*i\d|arc\b|battlemage|alchemist|gaudi|habana|granite|sapphire|"
                            r"emerald|sierra|clearwater|panther|lunar|meteor|arrow\s*lake|data\s*center\s*gpu|flex\s*\d|"
                            r"max\s*series|ponte|falcon\s*shores|jaguar\s*shores|crescent|npu|movidius|atom\b|\bgnr\b|\bspr\b|\bb(50|60|70|580|570)\b",
                            re.I)
PRECISION = re.compile(r"\b(INT\s?[0-9]{1,2}|UINT\s?[0-9]|FP\s?[0-9]{1,2}|BF\s?16|TF\s?32|NF4|MXFP4|W[48]A(?:8|16))\b", re.I)



def _clean_software(v):
    items = []
    for part in re.split(r"[,;\n]", v):
        p = _bullet(part)
        if p and p.casefold() not in NON_INTEL_SOFTWARE:
            items.append(p)
    return ", ".join(_dedupe(items))


def _clean_hardware(v):
    keep = [_bullet(ln) for ln in _lines(v) if INTEL_HW_WORDS.search(ln)]
    return "\n".join(_dedupe(keep))


def _clean_precision(v):
    found = [re.sub(r"\s+", "", m.group(1)).upper() for m in PRECISION.finditer(v)]
    return ", ".join(_dedupe(found))


def _clean_bu(v):
    low = v.casefold()
    cloud, edge = "cloud" in low, "edge" in low or "on-prem" in low or "on prem" in low
    if cloud and edge:
        return "Cloud, Edge"
    if edge:
        return "Edge"
    if cloud:
        return "Cloud"
    return v.strip()


def _clean_dependencies(v):
    """Normalise only affirmative, explicit approved dependency/ownership statements."""
    out = []
    lines = [_bullet(ln) for ln in _lines(v)] or [str(v or "").strip()]
    for txt in lines:
        low = txt.casefold()
        if not low:
            continue
        # Do not convert hypothetical, rejected or negated options into decisions.
        uncertain_or_rejected = bool(re.search(r"\b(not|no|never|rejected|ruled out|instead of|rather than|could|might|may|possible|option|consider|proposed)\b", low))
        if not uncertain_or_rejected:
            if re.search(r"\b(tse|intel)\s*[- ]led\s+optim", low):
                out.append("TSE-led optimization")
            if re.search(r"\b(self|customer|client|isv)\s*[- ]led\s+optim", low):
                out.append("Self-optimization (customer-led)")
            if re.search(r"\b(co-development|joint development|jointly develop)", low):
                out.append("Co-development")
        explicit_need = bool(re.search(r"\b(required?|requirement|needs?|needed|depends? on|dependency|must provide|please provide|availability of)\b", low))
        if explicit_need:
            if re.search(r"\b(client\s+)?(benchmark\s+)?scripts?\b", low):
                out.append("Availability of client benchmark scripts")
            elif re.search(r"\b(vm|virtual machine)\b", low):
                out.append("VM availability")
            elif re.search(r"\b(hardware|machine|system|platform)\b", low):
                out.append("Hardware availability")
    return _dedupe(out)


def _clean_ai_workload(v):
    return ", ".join(_dedupe([_bullet(p) for p in re.split(r"[,;\n]", v) if p.strip()]))


CLEANERS = {
    "intel_software_stack": _clean_software,
    "intel_target_hardware": _clean_hardware,
    "model_optimizations": _clean_precision,
    "bu": _clean_bu,
    "dependencies": _clean_dependencies,
    "ai_workload": _clean_ai_workload,
}
LIST_FIELDS = {"intel_contact", "isv_contact", "use_case", "performance_metrics", "success_criteria",
               "dependencies", "models", "intel_target_hardware"}


def clean_value(key: str, value) -> str:
    v = "\n".join(str(x) for x in value) if isinstance(value, (list, tuple)) else str(value or "")
    v = v.replace("\r", "").strip()
    v = re.sub(r"^```.*?\n|```$", "", v).strip()
    if v.casefold() in EMPTY_WORDS or re.fullmatch(r"(n/?a|not (provided|mentioned|specified|stated)).{0,40}", v, re.I):
        return ""
    if key in CLEANERS:
        return CLEANERS[key](v)
    if key in ("company_name", "product_name", "os"):
        return " ".join(v.split()) if key != "os" else "\n".join(_lines(v))
    if key in LIST_FIELDS:
        ls = _dedupe([_bullet(ln) for ln in _lines(v)])
        if len(ls) > 1:
            return "\n".join(f"- {x}" for x in ls)
        return ls[0] if ls else ""
    return v


# ------------------------------------------------------------------ approved defaults
CLIENT_HW = re.compile(r"ai\s*pc|core\s*ultra|client|laptop|local\s*pc|\bpc\b|edge\s*device|npu|igpu|panther|lunar\s*lake|meteor\s*lake|arrow\s*lake", re.I)
DISCRETE_HW = re.compile(r"\barc\b|battlemage|\bb(50|60|70|580|570)\b|gaudi|discrete|dedicated|accelerator|data\s*center\s*gpu|\bgpu\b", re.I)




def derive_defaults(ctx: dict) -> dict:
    """ctx: current best value per field. Returns {field: {"value":..., "reason":...}} for fields that are EMPTY.

    Model Optimizations (user decision: decided by the MODEL type, CV wins over Xeon):
        CV in workload                    -> INT4, INT8, FP16, FP32
        else explicitly identified very large model or Xeon -> INT4, INT8
        else standard LLM                -> INT8, FP16, FP32
    Intel Software Stack:
        Xeon + dedicated/discrete accelerator -> LLM-Scaler
        AI PC / local PC / client CPU / local edge device -> OpenVINO
    """
    out = {}
    wl = ctx.get("ai_workload", "") or ""
    hw = ctx.get("intel_target_hardware", "") or ""
    models = ctx.get("models", "") or ""

    if not (ctx.get("model_optimizations") or "").strip():
        is_cv = bool(re.search(r"\bCV\b|computer vision", wl, re.I))
        xeon = bool(re.search(r"xeon|granite|sapphire|emerald|\bgnr\b", hw, re.I))
        big = bool(re.search(r"very\s+large\s+model", models, re.I))
        llm = bool(re.search(r"\bLLM\b", wl, re.I))
        if is_cv:
            out["model_optimizations"] = {"value": "INT4, INT8, FP16, FP32", "reason": "Default rule: CV model"}
        elif big or xeon:
            out["model_optimizations"] = {"value": "INT4, INT8",
                                          "reason": "Default rule: " + ("very large model" if big else "Intel Xeon system")}
        elif llm:
            out["model_optimizations"] = {"value": "INT8, FP16, FP32", "reason": "Default rule: standard LLM"}

    if not (ctx.get("intel_software_stack") or "").strip() and hw.strip():
        xeon = re.search(r"xeon|granite|sapphire|emerald|\bgnr\b", hw, re.I)
        if xeon and DISCRETE_HW.search(hw):
            out["intel_software_stack"] = {"value": "LLM-Scaler", "reason": "Default rule: Xeon + dedicated accelerator"}
        elif CLIENT_HW.search(hw):
            out["intel_software_stack"] = {"value": "OpenVINO", "reason": "Default rule: AI PC / client / local edge device"}
    return out
