import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DEFAULT_ANALYZER = ROOT.parent / "local-ios-log-analyzer" / "analyze_log.py"
NO_FAILURE = "1. 첫 실패 지점: 명시적 실패 없음"
NO_EVIDENCE = "2. 근거 로그: 없음"
FAILURE_PREFIX = "1. 첫 실패 지점: "
MODEL_PREFIX = "3. 다음 확인 지점: "
MODEL_MESSAGES = {
    "timeout": "요청의 타임아웃 설정과 실제 요청 소요 시간을 확인하세요.",
    "decoding": "응답 JSON 필드의 실제 타입과 Swift DTO 선언을 비교하세요.",
}
METRICS = {"failure": "실패 여부", "evidence": "근거 줄", "model": "모델 확인 항목"}
STATUS_LABELS = {"pass": "통과", "fail": "실패", "skip": "미평가"}


def grade(condition, reason):
    return {"status": "pass" if condition else "fail", "detail": "" if condition else reason}


def rate_case(case, analyzer, model):
    expected = case["expected"]
    expected_line = expected["failure_line"]
    expected_check = expected["model_check"]
    log_file = ROOT / case["log_file"]
    metrics = ["failure"]
    if expected_line is not None:
        metrics.append("evidence")
    if expected_check is not None:
        metrics.append("model")

    command = [sys.executable, str(analyzer), str(log_file)]
    if model is not None:
        command.extend(["--model", model])

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            encoding="utf-8",
            timeout=135,
        )
    except subprocess.TimeoutExpired:
        return {metric: grade(False, "분석기가 135초 안에 종료되지 않았습니다.") for metric in metrics}

    if result.returncode:
        detail = result.stderr.strip().splitlines()
        reason = detail[-1] if detail else f"분석기 종료 코드 {result.returncode}"
        return {metric: grade(False, reason) for metric in metrics}

    lines = result.stdout.splitlines()
    failure = next((line for line in lines if line.startswith(FAILURE_PREFIX)), "")
    if expected_line is None:
        return {
            "failure": grade(
                failure == NO_FAILURE and NO_EVIDENCE in lines,
                f"실패와 근거가 없어야 합니다. 실제 첫 결과: {failure or '출력 없음'}",
            )
        }

    ratings = {
        "failure": grade(
            bool(failure.removeprefix(FAILURE_PREFIX).strip()) and failure != NO_FAILURE,
            "로그에 기록된 실패를 보고해야 합니다.",
        )
    }
    source_line = log_file.read_text(encoding="utf-8-sig").splitlines()[expected_line - 1]
    evidence = next((line for line in lines if line.startswith("2. 근거 로그")), "")
    ratings["evidence"] = grade(
        evidence == f"2. 근거 로그 ({expected_line}행): {source_line}",
        f"{expected_line}행 원문이 필요합니다. 실제 근거: {evidence or '출력 없음'}",
    )

    if expected_check is not None:
        suggestion = next(
            (line.removeprefix(MODEL_PREFIX) for line in lines if line.startswith(MODEL_PREFIX)),
            "",
        )
        unavailable = any(
            line.startswith(("Ollama 응답을 받지 못해", "Ollama 요청 실패 (HTTP"))
            for line in result.stderr.splitlines()
        )
        if unavailable:
            ratings["model"] = {"status": "skip", "detail": result.stderr.strip()}
        else:
            ratings["model"] = grade(
                suggestion == MODEL_MESSAGES[expected_check],
                f"기대 항목은 {expected_check}입니다. 실제 안내: {suggestion or '출력 없음'}",
            )

    return ratings


def main():
    parser = argparse.ArgumentParser(
        description="고정된 샘플로 로컬 iOS 로그 분석기를 평가합니다.",
        epilog="종료 코드: 0 전체 통과, 1 실패 있음, 2 실패 없이 미평가 있음.",
    )
    parser.add_argument("--analyzer", type=Path, default=DEFAULT_ANALYZER, help="analyze_log.py 경로")
    parser.add_argument("--model", help="평가에 사용할 Ollama 모델 이름 (생략하면 분석기 기본값)")
    parser.add_argument("--output", type=Path, help="결과를 저장할 JSON 파일 경로")
    args = parser.parse_args()
    analyzer = args.analyzer.expanduser().resolve()
    if not analyzer.is_file():
        parser.error(f"분석기를 찾을 수 없습니다: {analyzer}")

    cases = json.loads((ROOT / "eval_cases.json").read_text(encoding="utf-8"))["cases"]
    totals = {metric: {status: 0 for status in STATUS_LABELS} for metric in METRICS}
    results = []
    print(f"평가 모델: {args.model or '분석기 기본값'}")
    for case in cases:
        ratings = rate_case(case, analyzer, args.model)
        results.append({"id": case["id"], "checks": ratings})
        print(case["id"])
        for metric, rating in ratings.items():
            status = rating["status"]
            totals[metric][status] += 1
            detail = f" · {rating['detail']}" if rating["detail"] else ""
            print(f"  {METRICS[metric]} {STATUS_LABELS[status]}{detail}")

    print("\n전체 결과")
    for metric, counts in totals.items():
        evaluated = counts["pass"] + counts["fail"]
        score = f"{counts['pass']}/{evaluated} 통과" if evaluated else "평가된 항목 없음"
        print(f"  {METRICS[metric]} {score}, 미평가 {counts['skip']}건")

    if args.output:
        report = {"model_override": args.model, "summary": totals, "cases": results}
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if any(counts["fail"] for counts in totals.values()):
        return 1
    return 2 if any(counts["skip"] for counts in totals.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
