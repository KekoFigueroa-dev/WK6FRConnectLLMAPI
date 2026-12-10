"""Grade POST /enrich against eight hand-labelled cases. Calls the API, not Anthropic."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from api.llm.prompt_loader import PROMPT_VERSION

CASES_PATH = Path(__file__).resolve().parent / "cases.json"
DEFAULT_URL = "http://127.0.0.1:8000/enrich"
DEFAULT_TIMEOUT_SECONDS = 45.0
REQUIRED_CASE_COUNT = 8


def load_cases(path: Path = CASES_PATH) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or len(raw) != REQUIRED_CASE_COUNT:
        raise ValueError(f"expected exactly {REQUIRED_CASE_COUNT} cases")
    for case in raw:
        for field in ("id", "title", "expected_category"):
            if field not in case:
                raise ValueError(f"case missing {field}")
        if case["expected_category"] not in {"fiction", "nonfiction", "other"}:
            raise ValueError(f"invalid expected_category for {case['id']}")
    return raw


def _auth_headers() -> dict[str, str]:
    key = os.environ.get("API_ACCESS_KEY", "").strip()
    if not key:
        return {}
    return {"X-API-Key": key}  # value is never printed by this runner


def _post_case(
    url: str,
    case: dict[str, Any],
    timeout: float,
    client: httpx.Client | None = None,
) -> httpx.Response:
    payload = {"title": case["title"], "description": case.get("description")}
    headers = _auth_headers()
    if client is not None:
        return client.post(url, json=payload, headers=headers, timeout=timeout)
    return httpx.post(url, json=payload, headers=headers, timeout=timeout)


def evaluate_cases(
    cases: list[dict[str, Any]],
    *,
    url: str = DEFAULT_URL,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    matched = 0

    for case in cases:
        case_id = case["id"]
        print(f"running {case_id}", flush=True)
        try:
            response = _post_case(url, case, timeout, client=client)
        except httpx.HTTPError:
            failures.append({"id": case_id, "status_code": None, "reason": "http_error"})
            print(f"{case_id} FAIL transport", flush=True)
            continue

        if response.status_code != 200:
            failures.append({"id": case_id, "status_code": response.status_code})
            print(f"{case_id} FAIL status={response.status_code}", flush=True)
            continue

        try:
            body = response.json()
            returned = body.get("category")
        except ValueError:
            failures.append({"id": case_id, "status_code": 200, "reason": "invalid_json"})
            print(f"{case_id} FAIL invalid_json", flush=True)
            continue

        expected = case["expected_category"]
        if returned == expected:
            matched += 1
            print(f"{case_id} ok", flush=True)
            continue

        failures.append(
            {
                "id": case_id,
                "expected_category": expected,
                "returned_category": returned,
            }
        )
        print(f"{case_id} FAIL category", flush=True)

    total = len(cases)
    percentage = round((matched / total) * 100, 1) if total else 0.0
    return {
        "total_cases": total,
        "matched_cases": matched,
        "category_score": f"{matched}/{total}",
        "percentage": percentage,
        "prompt_version": PROMPT_VERSION,
        "evaluation_date": date.today().isoformat(),
        "failed_case_ids": [item["id"] for item in failures],
        "failures": failures,
    }


def format_report(result: dict[str, Any]) -> str:
    lines = [
        f"total_cases={result['total_cases']}",
        f"matched_cases={result['matched_cases']}",
        f"category_score={result['category_score']}",
        f"percentage={result['percentage']}",
        f"prompt_version={result['prompt_version']}",
        f"evaluation_date={result['evaluation_date']}",
        f"failed_case_ids={','.join(result['failed_case_ids']) or '(none)'}",
    ]
    for item in result["failures"]:
        if "status_code" in item and "expected_category" not in item:
            lines.append(f"failure id={item['id']} status={item.get('status_code')}")
        else:
            lines.append(
                "failure id={id} expected={expected} returned={returned}".format(
                    id=item["id"],
                    expected=item.get("expected_category"),
                    returned=item.get("returned_category"),
                )
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Grade POST /enrich on eight labelled cases")
    parser.add_argument("--url", default=DEFAULT_URL, help="Enrich endpoint URL")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Per-request HTTP timeout in seconds",
    )
    args = parser.parse_args(argv)
    result = evaluate_cases(load_cases(), url=args.url, timeout=args.timeout)
    print(format_report(result))
    return 0 if result["matched_cases"] == result["total_cases"] else 1


if __name__ == "__main__":
    sys.exit(main())
