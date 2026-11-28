#!/usr/bin/env python3
import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


LOGGER = logging.getLogger("golden_eval")


def configure_logging(log_level, log_file=None):
    level = getattr(logging, log_level.upper(), logging.INFO)
    if not isinstance(level, int):
        level = logging.INFO

    LOGGER.setLevel(level)
    LOGGER.propagate = False
    LOGGER.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    console = logging.StreamHandler()
    console.setFormatter(formatter)
    LOGGER.addHandler(console)

    if log_file:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        LOGGER.addHandler(file_handler)
        LOGGER.info("Runtime log: %s", path.resolve())


def write_report(report, output):
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    timestamped_path = output.with_name(
        "{}-{}{}".format(output.stem, timestamp, output.suffix)
    )
    serialized_report = json.dumps(report, indent=2) + "\n"
    collision = 0

    while True:
        candidate = timestamped_path
        if collision:
            candidate = timestamped_path.with_name(
                "{}-{}{}".format(
                    timestamped_path.stem,
                    collision,
                    timestamped_path.suffix,
                )
            )
        try:
            with candidate.open("x", encoding="utf-8") as report_file:
                report_file.write(serialized_report)
            return candidate
        except FileExistsError:
            collision += 1


def request_json(base_url, path, token=None, method="GET", body=None, headers=None):
    request_headers = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    if token:
        request_headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=data,
        headers=request_headers,
        method=method,
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read()
            LOGGER.debug(
                "HTTP %s %s -> %s (%.2f ms)",
                method,
                path,
                response.status,
                (time.monotonic() - started) * 1000,
            )
            return json.loads(raw.decode("utf-8")) if raw else None
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        LOGGER.error(
            "HTTP %s %s -> %s (%.2f ms): %s",
            method,
            path,
            error.code,
            (time.monotonic() - started) * 1000,
            detail,
        )
        raise RuntimeError("HTTP {} {}: {}".format(error.code, path, detail)) from error
    except urllib.error.URLError as error:
        LOGGER.error(
            "HTTP %s %s failed after %.2f ms: %s",
            method,
            path,
            (time.monotonic() - started) * 1000,
            error.reason,
        )
        raise


def multipart_upload(base_url, path, token, file_path):
    boundary = "findoc-eval-{}".format(time.time_ns())
    content = file_path.read_bytes()
    content_type = "application/pdf"
    prefix = (
        "--{0}\r\n"
        'Content-Disposition: form-data; name="file"; filename="{1}"\r\n'
        "Content-Type: {2}\r\n\r\n"
    ).format(boundary, file_path.name, content_type).encode("utf-8")
    suffix = ("\r\n--{}--\r\n".format(boundary)).encode("utf-8")

    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=prefix + content + suffix,
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "multipart/form-data; boundary=" + boundary,
            "Idempotency-Key": "golden-eval-" + str(time.time_ns()),
        },
        method="POST",
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            LOGGER.info(
                "Uploaded %s (%d bytes) -> HTTP %s (%.2f ms)",
                file_path.name,
                len(content),
                response.status,
                (time.monotonic() - started) * 1000,
            )
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        LOGGER.error(
            "Upload %s -> HTTP %s (%.2f ms): %s",
            file_path.name,
            error.code,
            (time.monotonic() - started) * 1000,
            detail,
        )
        raise RuntimeError("HTTP {} {}: {}".format(error.code, path, detail)) from error


def normalized(value):
    import re

    text = " ".join(str(value).lower().replace("-", " ").replace("–", " ").split())
    return re.sub(r"\s+", " ", text)


def authenticate(args):
    payload = {
        "tenantId": args.tenant_id,
        "username": args.username,
        "password": args.password,
    }
    LOGGER.info("Authenticating tenant=%s username=%s", args.tenant_id, args.username)
    result = request_json(args.base_url, "/api/v1/auth/token", method="POST", body=payload)
    LOGGER.info("Authentication succeeded")
    return result["accessToken"]


def upload_and_wait(args, token, document_path):
    LOGGER.info("Starting ingestion for %s", document_path)
    upload = multipart_upload(args.base_url, "/api/v1/documents/upload", token, document_path)
    document_id = upload["documentId"]
    LOGGER.info("Document uploaded: document_id=%s", document_id)
    deadline = time.monotonic() + args.ingestion_timeout
    poll_count = 0
    while time.monotonic() < deadline:
        status = request_json(
            args.base_url,
            "/api/v1/documents/{}/status".format(document_id),
            token=token,
        )
        poll_count += 1
        if status["status"] == "READY":
            if status["chunkCount"] <= 0:
                raise RuntimeError("Uploaded document has no indexed chunks")
            LOGGER.info(
                "Ingestion ready: document_id=%s chunks=%s polls=%s",
                document_id,
                status["chunkCount"],
                poll_count,
            )
            return document_id, status
        if status["status"] in {"FAILED", "DLQ"}:
            raise RuntimeError("Ingestion failed: {}".format(status.get("errorMessage")))
        LOGGER.info(
            "Waiting for ingestion: document_id=%s status=%s poll=%s",
            document_id,
            status["status"],
            poll_count,
        )
        time.sleep(args.poll_interval)
    raise RuntimeError("Timed out waiting for document ingestion")


def evaluate_case(args, token, document_id, case):
    started = time.monotonic()
    LOGGER.info(
        "Evaluating case id=%s category=%s",
        case["id"],
        case["category"],
    )
    response = request_json(
        args.base_url,
        "/api/v1/agent/query",
        token=token,
        method="POST",
        body={
            "query": case["question"],
            "documentIds": [document_id],
            "sessionId": None,
        },
        headers={"Idempotency-Key": "golden-" + case["id"] + "-" + str(time.time_ns())},
    )
    latency_ms = round((time.monotonic() - started) * 1000, 2)
    answer = normalized(response.get("answer", ""))
    required = [normalized(fact) for fact in case.get("requiredFacts", [])]
    forbidden = [normalized(fact) for fact in case.get("forbiddenFacts", [])]

    missing = [fact for fact, needle in zip(case.get("requiredFacts", []), required) if needle not in answer]
    present_forbidden = [fact for fact, needle in zip(case.get("forbiddenFacts", []), forbidden) if needle in answer]
    intent_match = normalized(response.get("intent", "")) == normalized(case.get("expectedIntent", ""))

    sources = response.get("sources", [])
    source_scope_match = all(source.get("documentId") == document_id for source in sources)
    source_text = normalized(" ".join(source.get("content", "") for source in sources))
    hints = [normalized(hint) for hint in case.get("sourceHints", [])]
    retrieval_hit = not hints or all(hint in source_text for hint in hints)

    passed = (
        not missing
        and not present_forbidden
        and intent_match
        and source_scope_match
        and retrieval_hit
    )
    LOGGER.info(
        "Case result id=%s status=%s latency_ms=%.2f intent_match=%s "
        "source_scope_match=%s retrieval_hit=%s source_count=%s "
        "missing_required=%s forbidden_present=%s",
        case["id"],
        "PASS" if passed else "FAIL",
        latency_ms,
        intent_match,
        source_scope_match,
        retrieval_hit,
        len(sources),
        len(missing),
        len(present_forbidden),
    )
    if not passed:
        LOGGER.warning(
            "Case detail id=%s missing_required=%s forbidden_present=%s",
            case["id"],
            json.dumps(missing, ensure_ascii=False),
            json.dumps(present_forbidden, ensure_ascii=False),
        )
    return {
        "id": case["id"],
        "category": case["category"],
        "passed": passed,
        "providerOffline": "[offline mode" in normalized(response.get("answer", "")),
        "latencyMs": latency_ms,
        "intent": response.get("intent"),
        "expectedIntent": case["expectedIntent"],
        "intentMatch": intent_match,
        "sourceScopeMatch": source_scope_match,
        "retrievalHit": retrieval_hit,
        "requiredFactsMissing": missing,
        "forbiddenFactsPresent": present_forbidden,
        "sourceCount": len(sources),
        "answer": response.get("answer", ""),
    }


def main():
    parser = argparse.ArgumentParser(description="Run the FinDocRAG golden document evaluation")
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument("--tenant-id", default="00000000-0000-0000-0000-000000000001")
    parser.add_argument("--username", default="demo@findoc.local")
    parser.add_argument("--password", default="demo123")
    parser.add_argument("--pdf", default="../sample-service-agreement.pdf")
    parser.add_argument("--fixture", default="src/test/resources/eval/sample-service-agreement.golden.json")
    parser.add_argument("--ingestion-timeout", type=float, default=180)
    parser.add_argument("--poll-interval", type=float, default=2)
    parser.add_argument("--request-delay", type=float, default=30)
    parser.add_argument("--minimum-pass-rate", type=float, default=0.8)
    parser.add_argument("--output", default="build/eval/golden-results.json")
    parser.add_argument("--log-file", default="build/eval/golden-eval.log")
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
    )
    args = parser.parse_args()
    configure_logging(args.log_level, args.log_file)

    if args.request_delay < 0:
        parser.error("--request-delay must be non-negative")

    fixture_path = Path(args.fixture).resolve()
    document_path = Path(args.pdf).resolve()
    LOGGER.info(
        "Starting golden evaluation base_url=%s fixture=%s pdf=%s",
        args.base_url,
        fixture_path,
        document_path,
    )
    if not fixture_path.is_file():
        raise RuntimeError("Golden fixture not found: {}".format(fixture_path))
    if not document_path.is_file():
        raise RuntimeError("Document not found: {}".format(document_path))

    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    LOGGER.info(
        "Loaded fixture document=%s cases=%s",
        fixture["document"],
        len(fixture["cases"]),
    )
    token = authenticate(args)
    document_id, document_status = upload_and_wait(args, token, document_path)
    results = []
    for index, case in enumerate(fixture["cases"]):
        results.append(evaluate_case(args, token, document_id, case))
        LOGGER.info(
            "Completed case %s/%s",
            index + 1,
            len(fixture["cases"]),
        )
        if index + 1 < len(fixture["cases"]) and args.request_delay:
            LOGGER.info(
                "Waiting %s seconds before next case",
                args.request_delay,
            )
            time.sleep(args.request_delay)
    passed = sum(1 for result in results if result["passed"])
    pass_rate = passed / len(results) if results else 0
    report = {
        "document": fixture["document"],
        "documentId": document_id,
        "chunkCount": document_status["chunkCount"],
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "providerOffline": sum(
            1 for result in results if result["providerOffline"]
        ),
        "passRate": pass_rate,
        "minimumPassRate": args.minimum_pass_rate,
        "averageLatencyMs": round(
            sum(result["latencyMs"] for result in results) / len(results),
            2,
        ) if results else 0,
        "results": results,
    }

    output = write_report(report, args.output)

    LOGGER.info(
        "Golden eval summary passed=%s/%s pass_rate=%.1f%% "
        "average_latency_ms=%.2f report=%s",
        passed,
        len(results),
        pass_rate * 100,
        report["averageLatencyMs"],
        output.resolve(),
    )
    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        LOGGER.info(
            "%s %s [%s]",
            status,
            result["id"],
            result["category"],
        )

    if pass_rate < args.minimum_pass_rate:
        LOGGER.error(
            "Pass rate %.1f%% is below threshold %.1f%%",
            pass_rate * 100,
            args.minimum_pass_rate * 100,
        )
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        LOGGER.exception("Golden eval failed")
        sys.exit(2)
