"""Shared file/API helpers for isolated experiments, not application services."""

import hashlib
import json
import math
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

from dotenv import load_dotenv
import requests


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/ai_validation"
DART = ROOT / "data/processed/dart_validation"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), "utf-8")
    temporary.replace(path)


def corpus():
    summary = read_json(DART / "summary.json")
    reports = []
    for report in summary["reports"]:
        blocks = read_json(ROOT / report["output"] / "blocks.json")
        reports.append({**report, "blocks": blocks})
    return reports


def config():
    load_dotenv(ROOT / ".env")
    return {
        "key": os.getenv("GMS_KEY") or os.getenv("GMS_API_KEY", ""),
        "base": os.getenv("GMS_BASE_URL", ""),
        "llm": os.getenv("LLM_MODEL", ""),
        "embedding": os.getenv("EMBEDDING_MODEL", ""),
    }


def missing_config(embedding=False):
    cfg = config()
    names = {"key": "GMS_KEY", "base": "GMS_BASE_URL"}
    names["embedding" if embedding else "llm"] = (
        "EMBEDDING_MODEL" if embedding else "LLM_MODEL"
    )
    return [name for key, name in names.items() if not cfg[key].strip()]


def cosine(left, right):
    if len(left) != len(right) or not left:
        raise ValueError("Embedding dimensions differ or are empty")
    if not all(math.isfinite(x) for x in left + right):
        raise ValueError("Non-finite embedding")
    norm = math.sqrt(sum(x*x for x in left) * sum(y*y for y in right))
    if not norm:
        raise ValueError("Zero-norm embedding")
    return sum(x*y for x, y in zip(left, right)) / norm


class APIError(Exception):
    pass


class GMS:
    """Explicit OpenAI-compatible HTTP experiment adapter.

    This adapter is a request template, not a claim that GMS supports it. Callers
    must supply --execute --protocol openai-compatible after checking GMS docs.
    No guessed base URL, model name, provider key or token-limit fallback.
    """

    def __init__(self, max_calls=4):
        self.cfg = config()
        url = urlsplit(self.cfg["base"])
        if (url.scheme != "https" or not url.hostname or url.username
                or url.password or url.query or url.fragment):
            raise APIError("HTTPS_BASE_URL_REQUIRED_WITHOUT_CREDENTIALS_OR_QUERY")
        if not self.cfg["key"]:
            raise APIError("GMS_KEY_MISSING")
        self.responses = url.path.rstrip("/").endswith("/responses")
        if self.responses:
            # Accept the explicit Responses endpoint without editing the .env.
            self.cfg["base"] = self.cfg["base"].rstrip("/").removesuffix("/responses")
        self.max_calls = max_calls
        self.events = []
        self.session = requests.Session()

    def request(self, endpoint, payload=None, cache=True):
        signature = json.dumps({
            "base": self.cfg["base"], "endpoint": endpoint, "payload": payload,
        }, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(signature.encode()).hexdigest()
        path = OUT / "http_cache" / f"{digest}.json"
        if cache and path.exists():
            result = read_json(path)
            self.events.append({"endpoint": endpoint, "cache": True})
            return result
        calls = sum(not event.get("cache") for event in self.events)
        if calls >= self.max_calls:
            raise APIError("EXPERIMENT_CALL_BUDGET_REACHED")
        start = time.perf_counter()
        event = {"endpoint": endpoint, "cache": False}
        try:
            response = self.session.request(
                "POST" if payload is not None else "GET",
                self.cfg["base"].rstrip("/") + "/" + endpoint,
                headers={"Authorization": "Bearer " + self.cfg["key"]},
                json=payload, timeout=(10, 90), allow_redirects=False,
            )
            event.update({
                "http_status": response.status_code,
                "latency_seconds": round(time.perf_counter() - start, 4),
                "rate_limit_headers": {
                    key: value for key, value in response.headers.items()
                    if key.lower().startswith("x-ratelimit")
                    or key.lower() == "retry-after"
                },
            })
            if response.status_code != 200:
                # No raw body/exception: gateways can echo authentication data.
                raise APIError(f"HTTP_{response.status_code}_STOP_NO_RETRY")
            result = response.json()
            if self.cfg["key"] in json.dumps(result, ensure_ascii=False):
                raise APIError("RESPONSE_SECRET_ECHO_REJECTED")
            event["usage"] = result.get("usage")
            if cache:
                save(path, result)
            return result
        except (requests.RequestException, ValueError):
            raise APIError("NETWORK_OR_RESPONSE_FORMAT_ERROR") from None
        finally:
            self.events.append(event)

    def chat(self, messages, schema=None):
        if self.responses:
            payload = {"model": self.cfg["llm"], "input": messages}
            if schema:
                payload["text"] = {"format": {
                    "type": "json_schema", "name": "validation_result",
                    "strict": True, "schema": schema,
                }}
            return self.request("responses", payload)
        payload = {"model": self.cfg["llm"], "messages": messages}
        if schema:
            payload["response_format"] = {
                "type": "json_schema", "json_schema": {
                    "name": "validation_result", "strict": True,
                    "schema": schema,
                },
            }
        return self.request("chat/completions", payload)

    def embed(self, texts):
        data = self.request("embeddings", {
            "model": self.cfg["embedding"], "input": texts,
        })
        rows = sorted(data["data"], key=lambda row: row["index"])
        if [r["index"] for r in rows] != list(range(len(texts))):
            raise APIError("EMBEDDING_INDEX_MISMATCH")
        vectors = [row["embedding"] for row in rows]
        for vector in vectors:
            cosine(vector, vector)
        if len({len(v) for v in vectors}) != 1:
            raise APIError("INCONSISTENT_DIMENSIONS")
        return vectors


def answer_text(response):
    if "choices" in response:
        return response["choices"][0]["message"]["content"]
    return "".join(
        item.get("text", "") for message in response.get("output", [])
        for item in message.get("content", []) if item.get("type") == "output_text"
    )


def execution_args(parser, max_calls):
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--protocol", choices=["openai-compatible"])
    parser.add_argument("--max-calls", type=int, default=max_calls)


def allowed(args):
    return args.execute and args.protocol == "openai-compatible"
