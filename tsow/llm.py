
"""Local LLM client for LM Studio (OpenAI-compatible) and Ollama (native API). Uses only `requests`.

Constrained decoding: we send the JSON schema to the server, which restricts token sampling so the
reply can only be valid JSON of that shape. If a server rejects the schema, we retry once without it
and rely on tolerant parsing.
"""
import json
import re
import time
import requests

try:
    from json_repair import repair_json
except Exception:  # optional dependency
    repair_json = None


class LLMError(RuntimeError):
    pass


def parse_json(text: str):
    """Tolerant parse: strips code fences / <think>, isolates the outer object, repairs trailing commas."""
    t = (text or "").strip()
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I).strip()
    if not t:
        raise LLMError("The model returned an empty response.")
    s, e = t.find("{"), t.rfind("}")
    if s >= 0 and e > s:
        t = t[s:e + 1]
    try:
        obj = json.loads(t)
    except Exception:
        try:
            obj = json.loads(re.sub(r",\s*([}\]])", r"\1", t))
        except Exception:
            if repair_json is None:
                raise LLMError("Model output was not valid JSON (install json-repair for auto-repair).")
            obj = repair_json(t, return_objects=True)
    if not isinstance(obj, dict):
        raise LLMError("Model output was JSON but not an object.")
    return obj


class LocalLLM:
    def __init__(self, provider="LM Studio", base_url="http://127.0.0.1:1234/v1", model="",
                 api_key="lm-studio", temperature=0.0, max_tokens=3000, num_ctx=16384, timeout=900):
        self.kind = "ollama" if provider.lower().startswith("ollama") else "openai"
        self.base_url = base_url.rstrip("/")
        self.model, self.api_key = model, api_key
        self.temperature, self.max_tokens = float(temperature), int(max_tokens)
        self.num_ctx, self.timeout = int(num_ctx), timeout

    # ---- helpers -----------------------------------------------------------------
    def list_models(self):
        try:
            if self.kind == "ollama":
                r = requests.get(f"{self.base_url}/api/tags", timeout=10)
                r.raise_for_status()
                return [m["name"] for m in r.json().get("models", [])]
            r = requests.get(f"{self.base_url}/models", headers=self._headers(), timeout=10)
            r.raise_for_status()
            return [m["id"] for m in r.json().get("data", [])]
        except Exception as exc:
            raise LLMError(f"Cannot reach the model server at {self.base_url}: {exc}")

    def _headers(self):
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    # ---- main call ---------------------------------------------------------------
    def chat_json(self, messages, schema, schema_name="tsow_extraction"):
        """Returns (parsed_dict, meta). meta has latency, finish reason, raw text, whether schema was used."""
        t0 = time.perf_counter()
        used_schema = True
        try:
            raw, finish = self._call(messages, schema, schema_name)
        except LLMError as exc:
            if "schema" in str(exc).lower() or "response_format" in str(exc).lower() or "format" in str(exc).lower():
                used_schema = False
                raw, finish = self._call(messages, None, schema_name)
            else:
                raise
        meta = {"latency_seconds": round(time.perf_counter() - t0, 2), "finish_reason": finish,
                "raw_response": raw, "schema_enforced": used_schema, "model": self.model}
        if finish in ("length", "max_tokens"):
            raise LLMError(f"Output hit the token limit ({self.max_tokens}) before the JSON finished. "
                           "Raise 'Max output tokens' or use 3 calls per source.")
        return parse_json(raw), meta

    def _call(self, messages, schema, schema_name):
        try:
            if self.kind == "ollama":
                body = {"model": self.model, "messages": messages, "stream": False,
                        "options": {"temperature": self.temperature, "num_ctx": self.num_ctx,
                                    "num_predict": self.max_tokens}}
                if schema:
                    body["format"] = schema
                r = requests.post(f"{self.base_url}/api/chat", json=body, timeout=self.timeout)
                if r.status_code >= 400:
                    raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")
                j = r.json()
                return j.get("message", {}).get("content", ""), j.get("done_reason")
            body = {"model": self.model, "messages": messages, "temperature": self.temperature,
                    "max_tokens": self.max_tokens, "stream": False}
            if schema:
                body["response_format"] = {"type": "json_schema",
                                           "json_schema": {"name": schema_name, "strict": True, "schema": schema}}
            r = requests.post(f"{self.base_url}/chat/completions", json=body, headers=self._headers(),
                              timeout=self.timeout)
            if r.status_code >= 400:
                raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")
            ch = r.json()["choices"][0]
            return ch["message"].get("content") or "", ch.get("finish_reason")
        except requests.RequestException as exc:
            raise LLMError(f"Model server error: {exc}")
