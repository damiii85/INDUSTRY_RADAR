"""Industry-code and explicit embedding experiments with publication cutoffs."""

import argparse
from datetime import datetime

from validation_common import (
    APIError, DART, GMS, OUT, allowed, corpus, cosine, execution_args,
    missing_config, read_json, save,
)


WEIGHTS = {"business": 0.4, "products": 0.4, "technology": 0.2}


def eligible(reports, cutoff):
    # Do not mistake fiscal year for the date the information became public.
    return [r for r in reports if r["rcept_dt"] <= cutoff]


def features(report):
    mapping = {"business": "overview", "products": "products", "technology": "research"}
    result = {}
    for field, category in mapping.items():
        selected = [b for b in report["blocks"] if b["category"] == category and b["kind"] == "P"]
        text = "\n".join(dict.fromkeys(b["text"] for b in selected))[:3000]
        result[field] = {"text": text, "source_blocks": [b["block_id"] for b in selected]}
    return result


def compare_vectors(prepared, vectors, mode):
    latest = {}
    for row in prepared:
        if row["company"] not in latest or row["year"] > latest[row["company"]]["year"]:
            latest[row["company"]] = row
    rows = []
    for company, query in latest.items():
        candidates = []
        for other in prepared:
            if other["company"] == company:
                continue
            if mode == "current" and other["rcept_no"] != latest[other["company"]]["rcept_no"]:
                continue
            if mode == "historical" and other["year"] >= query["year"]:
                continue
            left, right = vectors[query["rcept_no"]], vectors[other["rcept_no"]]
            parts = {f: cosine(left[f], right[f]) for f in WEIGHTS}
            candidates.append({
                "company": other["company"], "year": other["year"],
                "rcept_no": other["rcept_no"], "rcept_dt": other["rcept_dt"],
                "B_business_product_cosine": cosine(left["combined"], right["combined"]),
                "C_weighted_cosine": sum(WEIGHTS[f] * parts[f] for f in WEIGHTS),
                "component_cosines": parts, "candidate_feature_sources": other["features"],
            })
        for method in ["B_business_product_cosine", "C_weighted_cosine"]:
            ranked = sorted(candidates, key=lambda r: (-r[method], r["rcept_no"]))
            # One historical snapshot per company; repeated years are not companies.
            selected = {}
            for candidate in ranked:
                selected.setdefault(candidate["company"], candidate)
            rows.append({"query_company": company, "query_year": query["year"],
                         "query_receipt": query["rcept_no"], "mode": mode,
                         "method": method, "ranked": list(selected.values())})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    execution_args(parser, 8)
    parser.add_argument("--cutoff", default="20261207")
    args = parser.parse_args()
    datetime.strptime(args.cutoff, "%Y%m%d")
    suffix = "" if args.cutoff == "20261207" else "_" + args.cutoff
    all_reports = corpus()
    reports = eligible(all_reports, args.cutoff)
    prepared = [{
        "company": r["company"], "year": r["year"], "rcept_no": r["rcept_no"],
        "rcept_dt": r["rcept_dt"], "features": features(r),
    } for r in reports]
    save(OUT / f"similarity_inputs{suffix}.json", prepared)
    companies = read_json(DART / "summary.json")["companies"]
    industry = []
    for company in companies:
        code = company["profile"]["induty_code"]
        industry.append({
            "query_company": company["target_name"], "industry_code": code,
            "tied_exact_code_matches": sorted(c["target_name"] for c in companies
                if c["target_name"] != company["target_name"]
                and c["profile"]["induty_code"] == code),
        })
    result = {
        "cutoff": args.cutoff, "eligible_reports": len(prepared),
        "excluded_future_reports": [r["rcept_no"] for r in all_reports if r not in reports],
        "A_current_profile_exact_code": industry,
        "A_historical": "not_verified: current company profiles cannot be used as historical industry labels",
        "A_cutoff_warning": "Current profiles were collected 2026-12-07; A is not a historical-cutoff experiment.",
        "B_embedding": "not_executed", "C_weighted_embedding": "not_executed",
        "weights_experimental": WEIGHTS,
        "technology_input_warning": "research paragraphs are a proxy, not verified owned technologies",
        "missing": missing_config(True), "rankings": [],
        "generalization": "5 companies cannot establish recommendation accuracy",
    }
    if result["missing"] or not allowed(args):
        save(OUT / f"similarity_plan{suffix}.json", result)
        print("Industry A calculated; B/C not executed. Missing:", ", ".join(result["missing"]))
        return 2
    client = GMS(args.max_calls)
    try:
        texts = []
        keys = []
        for row in prepared:
            source = row["features"]
            for field in [*WEIGHTS, "combined"]:
                text = source[field]["text"] if field != "combined" else (
                    source["business"]["text"] + "\n" + source["products"]["text"]
                )
                if not text.strip():
                    raise APIError("EMPTY_FEATURE_REQUIRES_REVIEW")
                texts.append(text)
                keys.append((row["rcept_no"], field))
        values = []
        for start in range(0, len(texts), 8):
            values.extend(client.embed(texts[start:start+8]))
        vectors = {}
        for (receipt, field), vector in zip(keys, values):
            vectors.setdefault(receipt, {})[field] = vector
        save(OUT / f"similarity_vectors{suffix}.json", {
            "purpose": "company_snapshot_similarity_not_rag",
            "model": client.cfg["embedding"], "vectors": vectors,
        })
        result["rankings"] = compare_vectors(prepared, vectors, "current") + compare_vectors(prepared, vectors, "historical")
        result["B_embedding"] = result["C_weighted_embedding"] = "executed"
    except (APIError, ValueError, KeyError) as error:
        result["error"] = str(error) if isinstance(error, APIError) else type(error).__name__
    result["events"] = client.events
    save(OUT / f"similarity_results{suffix}.json", result)
    print("Similarity experiment saved; scores are not success probabilities.")
    return 1 if "error" in result else 0


if __name__ == "__main__":
    raise SystemExit(main())
