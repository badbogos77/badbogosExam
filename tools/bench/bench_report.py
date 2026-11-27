#!/usr/bin/env python3
"""측정 결과를 표로 만들고, 사람이 검수할 퀴즈 20문제를 평문 파일로 저장한다.

    python3 tools/bench/bench_report.py baseline                       # 요약 + 검수 파일
    python3 tools/bench/bench_report.py baseline after --doc docs/stage2-benchmark.md

문서에는 수치만 담고 원본 응답은 넣지 않는다.
"""

import argparse
import json
import random
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
DUMMY_OPTIONS = ["보기 A", "보기 B", "보기 C", "보기 D"]
# format 지정 없이 JSON을 요청하던 기존 단계 (format 을 쓰는 호출은 자동 포함)
JSON_STEPS = {"create_question_variations": "퀴즈 생성", "add_detailed_explanations": "해설 보강",
              "add_practice_examples": "예시 문제", "evaluate_study_content": "평가"}
MARKS = "①②③④"


def json_kind(call):
    step = call["label"].split("|")[0]
    if "품질 평가" in call["label"]:
        return "평가"
    if step in JSON_STEPS:
        return JSON_STEPS[step]
    return f"{step}" if call.get("format") else None


def parses(text):
    """(앱의 괄호 추출 방식으로 파싱 가능, 응답 전체가 순수 JSON)"""
    def ok(s):
        try:
            json.loads(s)
            return True
        except ValueError:
            return False

    starts = [i for i in (text.find("["), text.find("{")) if i >= 0]
    if not starts:
        return False, False
    begin = min(starts)
    end = text.rfind("]" if text[begin] == "[" else "}")
    return ok(text[begin:end + 1]), ok(text.strip())


def valid_question(q):
    if not isinstance(q, dict):
        return False
    options, answer = q.get("options"), q.get("correct_answer")
    return bool(q.get("question") and q.get("explanation") and isinstance(options, list) and len(options) == 4
                and options != DUMMY_OPTIONS and len({str(o) for o in options}) == 4
                and type(answer) is int and 0 <= answer <= 3)


def unsupported_years(result):
    """결과물에 언급됐지만 제공한 발췌의 [YYYY년 제N회] 머리글에는 없는 연도의 언급 횟수."""
    allowed = {y for c in result["calls"] for y in re.findall(r"\[(20\d\d)년 제\d+회", c.get("prompt", ""))}
    data = result.get("data") or {}
    if result["type"] == "study":
        texts = [data.get("summary"), data.get("organized_content"), data.get("examples")]
    elif result["type"] == "quiz":
        texts = [[q.get(k) for k in ("question", "explanation", "source_label")] for q in data.get("questions", [])]
    elif result["type"] == "note_detail":
        texts = [data.get("detail_markdown")]
    elif result["type"] == "analysis":
        texts = [data.get("patterns"), data.get("weak_topics"), data.get("study_plan")]
    else:
        texts = [data.get("answer")]
    found = re.findall(r"(?<!\d)(20[0-2]\d)(?!\d)", json.dumps(texts, ensure_ascii=False))
    return sum(y not in allowed for y in found)


def load(folder):
    results = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((folder / "results").glob("*.json"))]
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    return meta, {r["id"]: r for r in results}


def ratio(a, b):
    return f"{a}/{b} ({a / b:.0%})" if b else "-"


def metrics(folder):
    meta, results = load(folder)
    done = sum(i in results for i in meta["planned"])
    rows = {"코드 커밋": meta["commit"] + (" (가짜 LLM)" if meta["fake"] else ""),
            "측정 시작": meta["created"], "완료한 시나리오": f"{done}/{len(meta['planned'])}"}
    names = {"study": "학습자료", "chat": "챗봇", "note_detail": "오답 해설", "analysis": "오답 분석"}
    for key, name in names.items():
        r = results.get(key)
        if not r:
            continue
        out_tokens = sum(c.get("output_tokens") or 0 for c in r["calls"])
        rows[f"{name}: 시간(초)"] = str(r["seconds"])
        rows[f"{name}: LLM 호출 / 출력 토큰"] = f"{len(r['calls'])}회 / {out_tokens}"
        rows[f"{name}: HTTP"] = str(r["http_status"])
    if chat := results.get("chat"):
        rows["챗봇: 첫 토큰 / 답변 완료(초)"] = f"{chat['timings'].get('first_token_s')} / {chat['timings'].get('done_s')}"
    if study := results.get("study"):
        concepts = (study.get("data") or {}).get("key_concepts", [])
        dummy = not concepts or any(c.startswith("핵심 개념 ") for c in concepts)
        rows["학습자료: 핵심 개념"] = f"{len(concepts)}개" + (" (더미/없음)" if dummy else "")
        rows["학습자료: 예시 문제 수"] = str(len((study.get("data") or {}).get("examples", [])))
    if analysis := results.get("analysis"):
        rows["오답 분석: 취약 주제 수"] = str(len((analysis.get("data") or {}).get("weak_topics", [])))

    quizzes = [r for r in results.values() if r["type"] == "quiz"]
    if quizzes:
        returned = [q for r in quizzes for q in (r.get("data") or {}).get("questions", [])]
        success = 0
        for r in quizzes:
            qs = (r.get("data") or {}).get("questions", [])
            success += r["http_status"] == 200 and len(qs) == r["body"]["num_questions"] and all(map(valid_question, qs))
        seconds = [r["seconds"] for r in quizzes]
        calls = [len(r["calls"]) for r in quizzes]
        rows["퀴즈: 실행 성공률"] = ratio(success, len(quizzes))
        rows["퀴즈: 문제 유효율 (반환 기준)"] = ratio(sum(map(valid_question, returned)), len(returned))
        rows["퀴즈: 유효 문제 / 요청"] = ratio(sum(map(valid_question, returned)),
                                          sum(r["body"]["num_questions"] for r in quizzes))
        rows["퀴즈: 더미 문제 수"] = str(sum(isinstance(q, dict) and q.get("options") == DUMMY_OPTIONS for q in returned))
        rows["퀴즈: 실패(HTTP 200 아님)"] = str(sum(r["http_status"] != 200 for r in quizzes))
        rows["퀴즈: 시간(초) 중앙값 [최소~최대]"] = f"{statistics.median(seconds)} [{min(seconds)}~{max(seconds)}]"
        rows["퀴즈: LLM 호출 평균 [최소~최대]"] = f"{statistics.mean(calls):.1f} [{min(calls)}~{max(calls)}]"

    every = [c for r in results.values() for c in r["calls"]]
    kinds = {}
    for c in every:
        if kind := json_kind(c):
            lenient, pure = parses(c.get("response", ""))
            k = kinds.setdefault(kind, [0, 0, 0])
            k[0] += 1
            k[1] += lenient
            k[2] += pure
    total = [sum(v[i] for v in kinds.values()) for i in range(3)] if kinds else [0, 0, 0]
    rows["JSON 파싱 성공률 (전체, 괄호 추출)"] = ratio(total[1], total[0])
    rows["순수 JSON 비율 (전체)"] = ratio(total[2], total[0])
    for kind, (n, lenient, _) in sorted(kinds.items()):
        rows[f"JSON 파싱: {kind}"] = ratio(lenient, n)
    rows["길이 한도로 잘린 호출"] = str(sum(c.get("done_reason") == "length" for c in every))
    rows["LLM 호출 오류"] = str(sum("error" in c for c in every))
    rows["근거 없는 연도 언급 수"] = str(sum(map(unsupported_years, results.values())))
    temps = [r["gpu"]["max_temp"] for r in results.values() if r["gpu"]["max_temp"] is not None]
    clocks = [r["gpu"]["avg_busy_clock"] for r in results.values() if r["gpu"]["avg_busy_clock"]]
    rows["GPU 최고 온도(℃)"] = str(max(temps)) if temps else "-"
    rows["GPU 작업 중 평균 클럭(MHz)"] = str(round(statistics.mean(clocks))) if clocks else "-"
    rows["정답-해설 검수 (일치/불일치/불가)"] = tally(folder / "review_20.txt")
    return rows


def tally(path):
    if not path.exists():
        return "검수 파일 없음"
    marks = [line.split(":", 1)[1].strip().upper() for line in path.read_text(encoding="utf-8").splitlines()
             if line.startswith("판정")]
    done = [m for m in marks if m in ("O", "X", "?")]
    if not done:
        return f"미검수 ({len(marks)}문제)"
    return f"{done.count('O')}/{done.count('X')}/{done.count('?')} (미검수 {len(marks) - len(done)})"


def write_review(folder, count=20):
    path = folder / "review_20.txt"
    if path.exists():
        print(f"검수 파일이 이미 있어 덮어쓰지 않습니다: {path}")
        return
    meta, results = load(folder)
    waiting = [i for i in meta["planned"] if i.startswith("quiz") and i not in results]
    if waiting:  # 중간에 만들면 이후 실행의 문제가 빠지므로, 퀴즈를 모두 마친 뒤 만든다
        print(f"검수 파일은 퀴즈 실행을 모두 마치면 만듭니다. 남은 실행: {', '.join(waiting)}")
        return
    rng = random.Random(20)
    picked, rest = [], []
    for r in (x for x in results.values() if x["type"] == "quiz"):
        items = [(r, q) for q in (r.get("data") or {}).get("questions", []) if isinstance(q, dict)]
        rng.shuffle(items)
        picked += items[:2]  # 실행마다 2문제
        rest += items[2:]
    rng.shuffle(rest)
    picked = (picked + rest)[:count]
    lines = ["퀴즈 정답-해설 검수",
             "각 문제의 '판정:' 뒤에 O(정답과 해설이 맞음), X(틀림), ?(판단 불가) 중 하나를 적어 주세요.", ""]
    for n, (r, q) in enumerate(picked, 1):
        answer = q.get("correct_answer")
        label = f"{MARKS[answer]} (correct_answer={answer})" if type(answer) is int and 0 <= answer <= 3 \
            else f"범위 밖 (correct_answer={answer!r})"
        lines += [f"[{n:02d}] {r['id']} / {r['body']['subject']} / {r['body']['chapter']}",
                  f"문제: {q.get('question', '')}"]
        lines += [f"  {MARKS[i] if i < 4 else '-'} {o}" for i, o in enumerate(q.get("options") or [])]
        lines += [f"저장된 정답: {label}", f"해설: {q.get('explanation', '')}", "판정: ", "메모: ", "-" * 60]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"검수 파일({len(picked)}문제): {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("labels", nargs="+", help="비교할 측정 이름 (왼쪽부터)")
    parser.add_argument("--root", default=str(HERE.parents[1] / "bench_results"))
    parser.add_argument("--doc", help="표를 저장할 마크다운 파일")
    args = parser.parse_args()
    folders = [Path(args.root) / label for label in args.labels]
    for folder in folders:
        write_review(folder)
    data = [metrics(f) for f in folders]
    # 새로 측정하지 않은 항목은 이전 기록으로 채우고 ※ 를 붙인다
    reference = json.loads((HERE / "reference_stage1.json").read_text(encoding="utf-8"))
    note = ""
    for label, rows in zip(args.labels, data):
        if label == reference["label"]:
            missing = {k: f"{v} ※" for k, v in reference["rows"].items() if k not in rows}
            rows.update(missing)
            note = f"\n{reference['note']}\n" if missing else ""
    keys = list(dict.fromkeys(k for d in data for k in d))
    table = ["| 지표 | " + " | ".join(args.labels) + " |", "|---" * (len(data) + 1) + "|"]
    table += [f"| {k} | " + " | ".join(d.get(k, "-") for d in data) + " |" for k in keys]
    text = "\n".join(table) + "\n" + note
    print(text)
    if args.doc:
        header = ("# 2단계 측정 결과\n\n`tools/bench/` 로 측정했다. 발열 때문에 퀴즈 4회(각 5문제)만 반복하는 최소 구성을 "
                  "사용한다. **표본이 작아 성공률은 통계적으로 확인할 수 없고**, 경향을 보는 참고값이다.\n\n")
        Path(args.doc).write_text(header + text, encoding="utf-8")
        print(f"문서 저장: {args.doc}")


if __name__ == "__main__":
    main()
