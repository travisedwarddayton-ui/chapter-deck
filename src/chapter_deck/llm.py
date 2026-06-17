"""Tiny stdlib client for the local vLLM OpenAI-compatible endpoint.
No external deps — first-test honesty: real calls to the real local model or it fails loudly."""
from __future__ import annotations
import json, re, urllib.request, urllib.error

BASE = "http://localhost:8000/v1/chat/completions"
MODEL = "qwen3-30b"


def chat(system: str, user: str, *, max_tokens: int = 500, temperature: float = 0.7) -> str:
    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    req = urllib.request.Request(
        BASE, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"].strip()
    except urllib.error.URLError as e:  # fail loudly, no silent fallback
        raise RuntimeError(f"local vLLM call failed ({BASE}): {e}") from e


_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S)


def chat_json(system: str, user: str, *, max_tokens: int = 500, temperature: float = 0.3) -> dict:
    raw = chat(system + "\nReturn ONLY valid JSON, no prose.", user, max_tokens=max_tokens, temperature=temperature)
    m = _FENCE.search(raw)
    if m:
        raw = m.group(1)
    # grab the first balanced-looking object
    s, e = raw.find("{"), raw.rfind("}")
    if s != -1 and e != -1:
        raw = raw[s : e + 1]
    return json.loads(raw)
