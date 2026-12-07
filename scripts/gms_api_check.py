"""Small explicit-protocol GMS probes. Never prints credentials."""

import argparse
import json

from validation_common import (
    APIError, GMS, OUT, allowed, answer_text, config, execution_args, missing_config, save,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    execution_args(parser, 4)
    args = parser.parse_args()
    cfg = config()
    result = {
        "configuration": {k: bool(v.strip()) for k, v in cfg.items()},
        "status": "not_executed", "probes": {},
        "missing": sorted(set(missing_config() + missing_config(True))),
        "official_gms_limits": {
            "input_tokens": "unverified", "requests": "unverified",
            "cost_or_credits": "unverified",
        },
        "note": "Provider documentation is not proof of GMS gateway support.",
    }
    if result["missing"] or not allowed(args):
        result["status"] = "blocked_configuration" if result["missing"] else "awaiting_explicit_protocol"
        save(OUT / "gms_check_plan.json", result)
        print(result["status"], ", ".join(result["missing"]))
        return 2
    client = GMS(args.max_calls)
    probes = [
        ("plain_chat", lambda: client.chat([
            {"role": "user", "content": "Reply with the word OK only."},
        ])),
        ("json_schema", lambda: client.chat([
            {"role": "user", "content": "Return JSON with ok=true."},
        ], {"type": "object", "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"], "additionalProperties": False})),
        ("embedding", lambda: client.embed(["자동차 부품 기술 검증"])),
        ("models", lambda: client.request("models", cache=False)),
    ]
    for name, run in probes:
        try:
            data = run()
            if name == "plain_chat" and answer_text(data).strip() != "OK":
                raise APIError("PLAIN_RESPONSE_CONTENT_MISMATCH")
            if name == "json_schema" and json.loads(answer_text(data)) != {"ok": True}:
                raise APIError("STRUCTURED_RESPONSE_CONTENT_MISMATCH")
            if name == "embedding":
                result["probes"][name] = {"status": "success", "dimensions": len(data[0])}
            else:
                result["probes"][name] = {"status": "success", "response": data}
        except (APIError, KeyError, TypeError, ValueError) as error:
            result["probes"][name] = {
                "status": "failed", "error": str(error) if isinstance(error, APIError) else "RESPONSE_SHAPE_MISMATCH",
            }
            if isinstance(error, APIError) and any(s in str(error) for s in ("401", "403", "429", "BUDGET")):
                break
    result["events"] = client.events
    result["status"] = "executed_see_individual_probes"
    save(OUT / "gms_check.json", result)
    print("GMS probe records saved; support and limits require individual review.")
    core = ("plain_chat", "json_schema", "embedding")
    return 0 if all(result["probes"].get(k, {}).get("status") == "success" for k in core) else 1


if __name__ == "__main__":
    raise SystemExit(main())
