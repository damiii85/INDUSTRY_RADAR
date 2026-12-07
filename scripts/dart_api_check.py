"""File-only OpenDART feasibility check; no Django initialization or DB access.

Run from any directory with the project's Python environment. Raw responses are
cached, credentials/URLs with authentication parameters are never logged.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys
import time
import zipfile

from dotenv import load_dotenv
from lxml import etree
import requests


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://opendart.fss.or.kr/api/"
TARGETS = {
    "현대모비스": ["현대모비스"],
    "현대위아": ["현대위아"],
    "HL만도": ["HL만도", "에이치엘만도", "만도"],
    "현대트랜시스": ["현대트랜시스"],
    "에스엘": ["에스엘"],
}
MAX_RESPONSE = 80 * 1024 * 1024
MAX_UNPACKED = 300 * 1024 * 1024


class CheckError(Exception):
    """Messages contain only safe endpoint/status identifiers."""


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)


def parse_xml(content):
    # Reject entity declarations, even when hidden behind UTF-16 NUL bytes.
    check = content.replace(b"\x00", b"").upper()
    if b"<!DOCTYPE" in check or b"<!ENTITY" in check:
        raise CheckError("XML_DTD_OR_ENTITY_REJECTED")
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False,
        recover=False, huge_tree=False,
    )
    return etree.fromstring(content, parser=parser)


def parse_report_xml(content):
    """Normalize unescaped ampersands; explicitly record any recovery errors."""
    # Validate the declaration policy before any normalization or recovery.
    check = content.replace(b"\x00", b"").upper()
    if b"<!DOCTYPE" in check or b"<!ENTITY" in check:
        raise CheckError("XML_DTD_OR_ENTITY_REJECTED")
    text = content.decode("utf-8-sig")
    known_tags = {
        "DOCUMENT", "DOCUMENT-NAME", "FORMULA-VERSION", "COMPANY-NAME",
        "SUMMARY", "BODY", "COVER", "COVER-TITLE", "CORRECTION",
        "SECTION-1", "SECTION-2", "SECTION-3", "SECTION-4",
        "TITLE", "SUBTITLE", "P", "SPAN", "A", "TABLE", "TABLE-GROUP",
        "COLGROUP", "COL", "THEAD", "TBODY", "TFOOT", "TR", "TH", "TD",
        "TE", "TU", "LIBRARY", "EXTRACTION", "PGBRK", "IMAGE", "IMG",
        "IMG-CAPTION", "BR",
    }
    angle_repairs = 0

    def escape_text_tag(match):
        nonlocal angle_repairs
        candidate = match.group(0)
        if candidate.startswith("<?xml"):
            return candidate
        name = re.match(r"</?([A-Za-z0-9_-]+)(?:\s|/?>)", candidate)
        if name and name.group(1) in known_tags:
            return candidate
        angle_repairs += 1
        return candidate.replace("<", "&lt;").replace(">", "&gt;")

    # DART exports literal '<신 설>', '<램프 제품>' as if they were tags.
    # Preserve these strings as text, with a repair count and untouched raw XML.
    text = re.sub(r"<[^<>]*>", escape_text_tag, text)
    bare_amp = r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)"
    repairs = len(re.findall(bare_amp, text))
    normalized = re.sub(bare_amp, "&amp;", text).encode("utf-8")
    parser = etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False, recover=True,
    )
    tree = etree.fromstring(normalized, parser=parser)
    if tree is None:
        raise CheckError("XML_RECOVERY_FAILED")
    errors = [{"line": e.line, "column": e.column, "type": e.type_name} for e in parser.error_log]
    return tree, {
        "bare_ampersands_escaped": repairs,
        "literal_angle_strings_escaped": angle_repairs,
        "recovery_errors": errors,
    }


def zip_members(content):
    """Read bounded members; never trust archive paths or use extractall."""
    if not zipfile.is_zipfile(io.BytesIO(content)):
        raise CheckError("EXPECTED_ZIP")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        members = archive.infolist()
        if len(members) > 200 or sum(m.file_size for m in members) > MAX_UNPACKED:
            raise CheckError("ZIP_SIZE_LIMIT")
        for member in members:
            path = PurePosixPath(member.filename.replace("\\", "/"))
            if path.is_absolute() or ".." in path.parts or ":" in member.filename:
                raise CheckError("ZIP_UNSAFE_PATH")
            if member.is_dir():
                continue
            yield member.filename, archive.read(member)


class Client:
    def __init__(self, key, raw, refresh=False):
        self.key = key
        self.raw = raw
        self.refresh = refresh
        self.events = []
        self.session = requests.Session()

    def get(self, endpoint, params, relative_path, binary=False):
        path = self.raw / relative_path
        if path.exists() and not self.refresh:
            self.events.append({"endpoint": endpoint, "cache": True})
            return path.read_bytes() if binary else json.loads(path.read_text("utf-8"))
        safe_params = dict(params)
        for attempt in range(3):
            start = time.monotonic()
            try:
                with self.session.get(
                    BASE_URL + endpoint,
                    params={**safe_params, "crtfc_key": self.key},
                    timeout=(10, 90), stream=True, allow_redirects=False,
                ) as response:
                    status_code = response.status_code
                    body = bytearray()
                    for chunk in response.iter_content(65536):
                        body.extend(chunk)
                        if len(body) > MAX_RESPONSE:
                            raise CheckError("RESPONSE_SIZE_LIMIT")
                event = {
                    "endpoint": endpoint, "params": safe_params,
                    "http_status": status_code, "bytes": len(body),
                    "seconds": round(time.monotonic() - start, 3),
                    "attempt": attempt + 1, "cache": False,
                }
                self.events.append(event)
                if status_code in {429, 500, 502, 503, 504} and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                if status_code != 200:
                    raise CheckError(f"{endpoint}: HTTP_{status_code}")
                is_zip = zipfile.is_zipfile(io.BytesIO(body))
                if binary and is_zip:
                    result = bytes(body)
                    event["dart_status"] = "ZIP"
                else:
                    try:
                        data = json.loads(body)
                        dart_status = data.get("status", "UNKNOWN")
                    except (ValueError, UnicodeDecodeError):
                        xml = parse_xml(bytes(body))
                        dart_status = xml.findtext("status", "UNKNOWN")
                        data = {"status": dart_status}
                    event["dart_status"] = dart_status
                    if dart_status == "020":
                        raise CheckError(f"{endpoint}: DART_020_RATE_LIMIT_STOP")
                    if dart_status not in {"000", "013"} or binary:
                        raise CheckError(f"{endpoint}: DART_{dart_status}")
                    result = data
                path.parent.mkdir(parents=True, exist_ok=True)
                if binary:
                    if endpoint == "document.xml" and path.exists():
                        if path.read_bytes() != result:
                            digest = hashlib.sha256(result).hexdigest()[:16]
                            changed = path.with_name(f"{path.stem}_{digest}.zip")
                            changed.write_bytes(result)
                            raise CheckError("RECEIPT_CONTENT_CHANGED_REVIEW_REQUIRED")
                    temporary = path.with_suffix(path.suffix + ".tmp")
                    temporary.write_bytes(result)
                    temporary.replace(path)
                else:
                    write_json(path, result)
                time.sleep(0.3)
                return result
            except requests.RequestException as error:
                # requests exception text may contain the secret-bearing URL.
                self.events.append({
                    "endpoint": endpoint, "error_type": type(error).__name__,
                    "attempt": attempt + 1, "cache": False,
                })
                if attempt == 2:
                    raise CheckError(f"{endpoint}: NETWORK_FAILURE") from None
                time.sleep(2 ** attempt)
        raise CheckError(f"{endpoint}: RETRIES_EXHAUSTED")

    def filings(self, corp_code, final, start, end):
        result = []
        page = 1
        while True:
            data = self.get("list.json", {
                "corp_code": corp_code, "bgn_de": start, "end_de": end,
                "pblntf_detail_ty": "A001", "last_reprt_at": final,
                "page_no": page, "page_count": 100,
                "sort": "date", "sort_mth": "desc",
            }, f"lists/{corp_code}_{start}_{end}_{final}_{page}.json")
            result.extend(data.get("list", []))
            if page >= int(data.get("total_page", 0)):
                break
            page += 1
            if page > 100:
                raise CheckError("PAGINATION_LIMIT")
        return result


def fiscal_year(report_name):
    match = re.search(r"사업보고서\s*\((\d{4})\.(\d{2})\)", report_name)
    return int(match.group(1)) if match else None


def normalized_name(name):
    return re.sub(r"\s|주식회사|\(주\)", "", name)


def resolve_companies(content):
    members = list(zip_members(content))
    xmls = [(name, body) for name, body in members if name.lower().endswith(".xml")]
    if len(xmls) != 1:
        raise CheckError("CORP_CODE_XML_COUNT")
    tree = parse_xml(xmls[0][1])
    rows = [{child.tag: child.text or "" for child in row} for row in tree.findall("list")]
    companies = []
    for target, aliases in TARGETS.items():
        candidates = [row for row in rows if normalized_name(row["corp_name"]) in aliases]
        # Homonymous private companies exist (notably 에스엘). Prefer the sole
        # listed entity only when this resolves the ambiguity unambiguously.
        listed = [row for row in candidates if row.get("stock_code", "").strip()]
        if len(candidates) > 1 and len(listed) == 1:
            candidates = listed
        if len(candidates) != 1:
            raise CheckError(f"COMPANY_MATCH_NOT_UNIQUE: {target}: {len(candidates)}")
        companies.append({"target_name": target, **candidates[0]})
    return companies


def local_tag(element):
    return etree.QName(element).localname.upper() if isinstance(element.tag, str) else ""


def text_of(element):
    return re.sub(r"\s+", " ", " ".join(element.itertext())).strip()


def classify_section(title):
    if "연구" in title or "개발활동" in title or "주요계약" in title:
        return "research"
    if "제품" in title or "서비스" in title:
        return "products"
    if "매출" in title or "수주" in title:
        return "sales"
    if "사업의 개요" in title or "사업의 내용" in title:
        return "overview"
    if "기타 참고" in title or "신규사업" in title:
        return "context"
    return "other"


def analyze_report(content, metadata, output):
    members = list(zip_members(content))
    structures = []
    documents = []
    for member, body in members:
        if not member.lower().endswith(".xml"):
            continue
        tree, parsing = parse_report_xml(body)
        tags = Counter(local_tag(e) for e in tree.iter())
        titles = [text_of(e) for e in tree.iter() if local_tag(e) in {"TITLE", "SUBTITLE"}]
        structures.append({
            "member": member, "bytes": len(body), "root": local_tag(tree),
            "tags": dict(tags), "titles": titles, "parsing": parsing,
        })
        documents.append((member, body, tree))
    if not documents:
        raise CheckError("REPORT_NO_XML")
    # Select by actual annual-report contents rather than zip filename ordering.
    member, body, tree = max(documents, key=lambda item: (
        item[2].findtext("DOCUMENT-NAME", "") == "사업보고서",
        sum("사업의 내용" in text_of(e) for e in item[2].iter() if local_tag(e) == "TITLE"),
        len(item[1]),
    ))
    report_dir = output / metadata["corp_code"] / str(metadata["year"])
    report_dir.mkdir(parents=True, exist_ok=True)
    blocks = []
    chapter = ""
    section = ""
    in_business = False
    for element in tree.iter():
        tag = local_tag(element)
        if tag in {"TITLE", "SUBTITLE"}:
            title = text_of(element)
            if re.match(r"^[IVX]+\.", title):
                chapter = title
                in_business = bool(re.match(r"^II\.\s*사업의\s*내용", title))
            section = title
        if not in_business or tag not in {"P", "TABLE"}:
            continue
        if any(local_tag(parent) in {"TABLE", "P"} for parent in element.iterancestors()):
            continue
        text = text_of(element)
        if not text:
            continue
        block_id = f"{metadata['rcept_no']}:b{len(blocks):05d}"
        block = {
            "block_id": block_id, "chapter": chapter, "section": section,
            "category": classify_section(section), "kind": tag,
            "xpath": tree.getroottree().getpath(element), "text": text,
            "source_line": element.sourceline,
        }
        if tag == "TABLE":
            block["rows"] = [
                [text_of(cell) for cell in row if local_tag(cell) in {"TD", "TH", "TE"}]
                for row in element.iter() if local_tag(row) == "TR"
            ]
        blocks.append(block)
    write_json(report_dir / "blocks.json", blocks)
    if not blocks:
        raise CheckError("BUSINESS_SECTION_EMPTY")
    write_json(report_dir / "structure.json", structures)
    (report_dir / "business.txt").write_text(
        "\n\n".join(f"[{b['block_id']}] {b['section']}\n{b['text']}" for b in blocks),
        encoding="utf-8",
    )
    # Preserve a controlled local XML filename, not a user-controlled zip path.
    raw_xml = ROOT / "data/raw/dart_validation/extracted" / f"{metadata['rcept_no']}.xml"
    if not raw_xml.exists():
        raw_xml.parent.mkdir(parents=True, exist_ok=True)
        raw_xml.write_bytes(body)
    snapshot = {
        **metadata, "purpose": "company_similarity_input_not_rag",
        "extraction": "rule-based source blocks; not LLM facts or validated business stages",
        "features": {
            category: [{"block_id": b["block_id"], "text": b["text"]} for b in blocks if b["category"] == category]
            for category in ["overview", "products", "research"]
        },
    }
    write_json(report_dir / "similarity_input.json", snapshot)
    # Character-based preview only: no embedding tokenizer/model is assumed.
    chunks = []
    for block in blocks:
        for index, start in enumerate(range(0, len(block["text"]), 1300)):
            chunks.append({
                "chunk_id": f"{block['block_id']}:c{index}", **metadata,
                "block_id": block["block_id"], "section": block["section"],
                "xpath": block["xpath"], "kind": block["kind"],
                "source_line": block["source_line"],
                "char_start": start, "char_end": min(start + 1500, len(block["text"])),
                "text": block["text"][start:start + 1500],
                "strategy": "1500 characters / 200 overlap preview; embedding not run",
            })
            if start + 1500 >= len(block["text"]):
                break
    with (report_dir / "rag_chunks.jsonl").open("w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    return {
        **metadata, "archive_members": [name for name, _ in members],
        "main_xml_member": member, "sha256_zip": hashlib.sha256(content).hexdigest(),
        "main_parsing": next(s["parsing"] for s in structures if s["member"] == member),
        "zip_bytes": len(content), "xml_bytes": len(body),
        "business_blocks": len(blocks), "business_chars": sum(len(b["text"]) for b in blocks),
        "categories": dict(Counter(b["category"] for b in blocks)),
        "chunks": len(chunks), "output": str(report_dir.relative_to(ROOT)),
    }


def lexical_similarity(reports, output):
    """Transparent, non-embedding baseline; measures text overlap, not success."""
    documents = []
    for report in reports:
        blocks = json.loads((ROOT / report["output"] / "blocks.json").read_text("utf-8"))
        selected = [b for b in blocks if b["category"] in {"overview", "products"} and b["kind"] == "P"]
        text = " ".join(dict.fromkeys(b["text"] for b in selected))
        features = Counter()
        for word in re.findall(r"[가-힣]{3,}|[a-zA-Z]{3,}", text.lower()):
            features.update(word[i:i + 3] for i in range(len(word) - 2))
        documents.append((report, features, [b["block_id"] for b in selected]))
    frequencies = Counter()
    for _, features, _ in documents:
        frequencies.update(features.keys())
    vectors = []
    for _, features, _ in documents:
        values = {
            term: (1 + math.log(count)) * (1 + math.log((1 + len(documents)) / (1 + frequencies[term])))
            for term, count in features.items()
        }
        norm = math.sqrt(sum(value * value for value in values.values())) or 1
        vectors.append({term: value / norm for term, value in values.items()})
    latest = {}
    for index, (report, _, _) in enumerate(documents):
        if report["company"] not in latest or report["year"] > documents[latest[report["company"]]][0]["year"]:
            latest[report["company"]] = index
    rows = []
    for name, query_index in latest.items():
        for mode in ("current", "historical"):
            matches = []
            for index, (candidate, _, block_ids) in enumerate(documents):
                if candidate["company"] == name:
                    continue
                query = documents[query_index][0]
                if (mode == "current" and candidate["year"] != query["year"]) or (mode == "historical" and candidate["year"] >= query["year"]):
                    continue
                common = vectors[query_index].keys() & vectors[index].keys()
                score = sum(vectors[query_index][term] * vectors[index][term] for term in common)
                matches.append({
                    "company": candidate["company"], "year": candidate["year"],
                    "rcept_no": candidate["rcept_no"], "cosine": round(score, 6),
                    "source_blocks": block_ids,
                    "later_reports": [{"year": r["year"], "rcept_no": r["rcept_no"]} for r in reports if r["company"] == candidate["company"] and r["year"] > candidate["year"]],
                })
            rows.append({
                "query_company": name, "query_year": documents[query_index][0]["year"],
                "query_blocks": documents[query_index][2], "mode": mode,
                "matches": sorted(matches, key=lambda r: (-r["cosine"], r["rcept_no"])),
            })
    write_json(output / "lexical_similarity.json", {
        "method": "sublinear TF-IDF character trigrams within Korean/English words; overview/product paragraphs only; cosine",
        "warning": "Descriptive feasibility baseline fitted on all collected reports; not a time-safe backtest, embedding test, recommendation evaluation or success probability. Historical results can repeat the same company.",
        "rows": rows,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default="20261207", help="Filing cutoff YYYYMMDD")
    parser.add_argument("--start", default="20240101", help="Filing search start, not fiscal year")
    parser.add_argument("--years", nargs="+", type=int, default=[2023, 2024, 2025])
    parser.add_argument("--refresh", action="store_true", help="Refetch API responses; preserves receipt-specific archives")
    args = parser.parse_args()
    for date in (args.as_of, args.start):
        datetime.strptime(date, "%Y%m%d")
    load_dotenv(ROOT / ".env")
    key = os.getenv("DART_API_KEY", "").strip()
    if len(key) != 40 or not key.isalnum():
        print("DART_API_KEY missing or invalid format; no credential printed.")
        return 1
    raw = ROOT / "data/raw/dart_validation"
    output = ROOT / "data/processed/dart_validation"
    client = Client(key, raw, args.refresh)
    summary = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "filing_cutoff": args.as_of, "search_start": args.start,
        "target_years": args.years, "expected_reports": len(TARGETS) * len(args.years),
        "companies": [], "reports": [], "missing": [], "errors": [],
        "gms_llm": "not_verified", "embedding": "not_verified",
    }
    try:
        content = client.get("corpCode.xml", {}, "corpCode.zip", binary=True)
        companies = resolve_companies(content)
        write_json(output / "companies.json", companies)
        for company in companies:
            name, code = company["target_name"], company["corp_code"]
            print(f"Collecting {name} ({code})", flush=True)
            info = client.get("company.json", {"corp_code": code}, f"companies/{code}.json")
            summary["companies"].append({**company, "profile": info})
            all_rows = client.filings(code, "N", args.start, args.as_of)
            final_rows = client.filings(code, "Y", args.start, args.as_of)
            write_json(output / f"filings_{code}.json", {"all": all_rows, "final": final_rows})
            for year in args.years:
                candidates = [row for row in all_rows if fiscal_year(row["report_nm"]) == year]
                finals = [row for row in final_rows if fiscal_year(row["report_nm"]) == year]
                if len(finals) != 1:
                    summary["missing"].append({
                        "company": name, "year": year, "reason": "final_report_not_unique",
                        "all_candidates": candidates, "final_candidates": finals,
                    })
                    continue
                selected = finals[0]
                receipt = selected["rcept_no"]
                metadata = {
                    "company": name, "corp_code": code, "year": year,
                    "rcept_no": receipt, "rcept_dt": selected["rcept_dt"],
                    "report_nm": selected["report_nm"],
                    "source_url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}",
                    "version_candidates": candidates,
                }
                try:
                    archive = client.get("document.xml", {"rcept_no": receipt}, f"reports/{receipt}.zip", binary=True)
                    result = analyze_report(archive, metadata, output)
                    summary["reports"].append(result)
                    print(f"  {year}: {receipt}, {result['business_blocks']} business blocks", flush=True)
                except (CheckError, etree.XMLSyntaxError, zipfile.BadZipFile) as error:
                    summary["errors"].append({"company": name, "year": year, "error_type": type(error).__name__})
                    if isinstance(error, CheckError) and "020" in str(error):
                        raise
    except (CheckError, etree.XMLSyntaxError, zipfile.BadZipFile, ValueError, OSError) as error:
        # Do not print raw external exception strings.
        summary["errors"].append({"error_type": type(error).__name__, "safe_code": str(error) if isinstance(error, CheckError) else "LOCAL_OR_PARSE_FAILURE"})
    finally:
        summary["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        summary["api_events"] = client.events
        summary["network_requests"] = sum(not e.get("cache") for e in client.events)
        summary["download_bytes"] = sum(e.get("bytes", 0) for e in client.events)
        if summary["reports"]:
            lexical_similarity(summary["reports"], output)
        write_json(output / "summary.json", summary)
        run_name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        write_json(output / "runs" / f"{run_name}.json", summary)
        print(f"Reports {len(summary['reports'])}/{summary['expected_reports']}; missing {len(summary['missing'])}; errors {len(summary['errors'])}")
    if summary["errors"]:
        return 1
    if summary["missing"] or len(summary["reports"]) != summary["expected_reports"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
