#!/usr/bin/env python3
"""고정된 시나리오를 한 번에 하나씩 실행해 측정한다. 중단되면 같은 명령으로 이어서 실행한다.

    python3 tools/bench/bench_run.py baseline --limit 1      # 한 번에 1개씩

- 기본 구성(minimal)은 퀴즈 4회다. 전체 14개는 --profile full.
- 완료한 시나리오는 bench_results/<이름>/results/ 에 저장되고 다시 실행하지 않는다.
- GPU가 --cool 온도 아래로 식은 뒤 시작하고, --stop 온도에 이르면 중단한다.
- 실행 중 PC가 절전에 들어간 것이 감지되면 그 시나리오 결과를 버리고 다시 실행한다.
- 측정 중에는 앱 코드를 바꾸지 않는다. 코드가 달라지면 이어서 실행을 거부한다.
"""

import argparse
import fcntl
import http.client as http_client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLLAMA = "http://127.0.0.1:11434"
SAMPLE_SECONDS = 10
SUSPEND_GAP = 90  # 표본 간격이 이보다 벌어지면 절전으로 판단


class Abort(Exception):
    """측정을 신뢰할 수 없어 전체 실행을 멈춘다."""


def say(message):
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


def http(method, url, body=None, timeout=3600):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode(errors="replace")[:500]}


class Gpu:
    def __init__(self, fake):
        self.fake = fake

    def read(self):
        if self.fake:
            return {"temp": int(os.environ.get("BENCH_FAKE_TEMP", "40")), "clock": 0, "util": 0}
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=temperature.gpu,clocks.sm,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=30, check=True).stdout.splitlines()[0]
        temp, clock, util = (int(float(x)) for x in out.split(","))
        return {"temp": temp, "clock": clock, "util": util}


class Monitor(threading.Thread):
    """실행 중 온도와 클럭을 기록하고, 과열이나 절전이 감지되면 서버를 끈다."""

    def __init__(self, gpu, server, stop_temp):
        super().__init__(daemon=True)
        self.gpu, self.server, self.stop_temp = gpu, server, stop_temp
        self.samples, self.reason, self.done = [], None, threading.Event()

    def run(self):
        last = time.time()
        while True:
            now = time.time()
            if now - last > SUSPEND_GAP:
                self.reason = "suspended"
            last = now
            try:
                sample = self.gpu.read()
                self.samples.append(sample)
                if sample["temp"] >= self.stop_temp:
                    self.reason = "hot"
            except Exception as e:  # 일시적인 nvidia-smi 오류는 기록만 한다
                say(f"GPU 조회 실패: {type(e).__name__}")
            if self.reason:
                self.server.kill()
                return
            if self.done.wait(SAMPLE_SECONDS):
                return

    def summary(self):
        busy = [s["clock"] for s in self.samples if s["util"] > 50]
        return {"max_temp": max((s["temp"] for s in self.samples), default=None),
                "avg_busy_clock": round(sum(busy) / len(busy)) if busy else None,
                "samples": len(self.samples)}


def read_env(repo):
    values = {"OLLAMA_MODEL": "gemma3:4b", "OLLAMA_NUM_CTX": "8192", "OLLAMA_NUM_PREDICT": "4096"}
    env = repo / "backend/.env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() in values:  # 측정에 필요한 값만 읽는다
                values[key.strip()] = value.strip()
    return values


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def check_meta(repo, out, settings, fake, allow_dirty, planned):
    dirty = git(repo, "status", "--porcelain", "--", "backend")
    if dirty and not allow_dirty:
        raise Abort("backend/ 에 커밋하지 않은 변경이 있습니다. 커밋한 뒤 측정하세요.")
    current = {"app_tree": git(repo, "rev-parse", "HEAD:backend/app"), "settings": settings, "fake": fake}
    path = out / "meta.json"
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        changed = [k for k, v in current.items() if saved[k] != v]
        if changed:
            raise Abort(f"이전 측정과 조건이 다릅니다({', '.join(changed)}). 다른 이름으로 실행하세요.")
        return
    current.update(commit=git(repo, "rev-parse", "--short", "HEAD"),
                   created=datetime.now().isoformat(timespec="seconds"), planned=planned)
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")


def cool_down(gpu, target, limit=1800):
    start = time.monotonic()
    while (temp := gpu.read()["temp"]) >= target:
        if time.monotonic() - start > limit:
            raise Abort(f"{limit // 60}분 동안 {target}℃ 아래로 식지 않았습니다. 통풍을 확인하세요.")
        say(f"냉각 대기: GPU {temp}℃ (목표 {target}℃ 미만)")
        time.sleep(30)


def warm_up(settings):
    """모델 적재 시간이 측정에 섞이지 않게 미리 올린다."""
    status, data = http("POST", OLLAMA + "/api/generate", {
        "model": settings["OLLAMA_MODEL"], "prompt": "준비", "stream": False, "keep_alive": "10m",
        "options": {"num_ctx": int(settings["OLLAMA_NUM_CTX"]), "num_predict": 1}}, timeout=600)
    if status != 200:
        raise Abort(f"Ollama 준비 호출 실패: HTTP {status}")


def unload(settings):
    try:
        http("POST", OLLAMA + "/api/generate", {"model": settings["OLLAMA_MODEL"], "keep_alive": 0}, timeout=60)
    except Exception:
        say("모델 내리기 실패: `ollama stop` 으로 확인하세요.")


def call_api(base, method, path, body=None):
    """작업 큐(202 + job_id) 방식으로 바뀐 뒤에도 같은 시나리오를 쓸 수 있게 한다."""
    status, data = http(method, base + path, body)
    if status != 202 or "job_id" not in data:
        return status, data
    while True:
        status, job = http("GET", f"{base}/api/jobs/{data['job_id']}")
        if status != 200:
            return status, job
        if job["status"] == "succeeded":
            return 200, job["result"]
        if job["status"] in ("failed", "cancelled"):
            return job.get("http_status", 500), {"error": job.get("error"), "job_status": job["status"]}
        time.sleep(3)


def run_chat(base, body):
    req = urllib.request.Request(base + "/api/chat/stream", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    start, answer, events, timings = time.monotonic(), "", [], {}
    try:
        with urllib.request.urlopen(req, timeout=3600) as res:
            for raw in res:
                line = raw.decode().strip()
                if not line.startswith("data: "):
                    continue
                elapsed = round(time.monotonic() - start, 1)
                if line[6:] == "[DONE]":
                    timings["done_s"] = elapsed
                    continue
                event = json.loads(line[6:])
                if "token" in event:
                    timings.setdefault("first_token_s", elapsed)
                    answer += event["token"]
                else:
                    events.append(event)
            status = res.status
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode(errors="replace")[:500]}, timings
    return status, {"answer": answer, "events": events}, timings


def execute(base, scenario):
    kind, timings = scenario["type"], {}
    if kind == "study":
        status, data = call_api(base, "POST", "/api/study/organize", scenario["body"])
    elif kind == "quiz":
        status, data = call_api(base, "POST", "/api/quiz/generate", scenario["body"])
    elif kind == "note_detail":
        status, data = call_api(base, "POST", f"/api/notes/wrong-answers/{scenario['note_id']}/detail")
    elif kind == "analysis":
        status, data = call_api(base, "POST", "/api/notes/analyze")
    else:
        status, data, timings = run_chat(base, scenario["body"])
    return status, data, timings


def free_port():
    """실행마다 비어 있는 포트를 골라, 다른 서버의 응답을 측정하는 것을 막는다."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(args, repo, workdir, calls, port):
    log = (workdir / "server.log").open("w", encoding="utf-8")
    cmd = [str(repo / "backend/venv/bin/python"), str(HERE / "bench_server.py"),
           "--repo", str(repo), "--db", str(workdir / "bench.db"), "--calls", str(calls),
           "--port", str(port), "--seed", str(HERE / "scenarios.json")]
    if args.fake:
        cmd.append("--fake")
    server = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    deadline = time.monotonic() + 180
    try:
        while time.monotonic() < deadline and server.poll() is None:
            try:
                if http("GET", f"http://127.0.0.1:{port}/health", timeout=5)[0] == 200:
                    return server
            except OSError:
                time.sleep(1)
    except BaseException:  # 시작을 기다리다 중단해도 서버를 남기지 않는다
        server.kill()
        server.wait()
        raise
    server.kill()
    raise Abort(f"서버가 시작되지 않았습니다. {workdir / 'server.log'} 를 확인하세요.")


def run_scenario(args, repo, out, gpu, settings, scenario):
    workdir = out / "work" / scenario["id"]
    shutil.rmtree(workdir, ignore_errors=True)  # 이전에 중단된 시도의 흔적만 지운다
    workdir.mkdir(parents=True)
    calls = workdir / "calls.jsonl"
    if not args.fake:
        cool_down(gpu, args.cool)
        warm_up(settings)
    port = free_port()
    server = start_server(args, repo, workdir, calls, port)
    monitor = Monitor(gpu, server, args.stop)
    try:
        monitor.start()
        started, clock = datetime.now().isoformat(timespec="seconds"), time.monotonic()
        try:
            status, data, timings = execute(f"http://127.0.0.1:{port}", scenario)
            failure = None
        except (OSError, ValueError, KeyError, http_client.HTTPException) as e:
            status, data, timings, failure = None, None, {}, type(e).__name__
        seconds = round(time.monotonic() - clock, 1)
        monitor.done.set()
        monitor.join()
        if monitor.reason == "hot":
            raise Abort(f"GPU가 {args.stop}℃에 도달해 중단했습니다. 식힌 뒤 같은 명령으로 이어서 실행하세요.")
        if monitor.reason == "suspended":
            say(f"{scenario['id']}: 절전이 감지되어 결과를 버립니다.")
            return False
        if failure or server.poll() is not None:  # 서버가 죽은 실행은 결과로 인정하지 않는다
            failure = failure or "서버 종료"
            raise Abort(f"{scenario['id']}: 서버 통신 실패({failure}). server.log 를 확인하세요.")
        rows = [json.loads(x) for x in calls.read_text(encoding="utf-8").splitlines()] if calls.exists() else []
        if any("Connect" in r.get("error", "") for r in rows):
            raise Abort("Ollama 연결 오류가 기록됐습니다. 서비스를 확인하세요.")
        result = {**scenario, "started": started, "seconds": seconds, "http_status": status,
                  "timings": timings, "gpu": monitor.summary(), "data": data, "calls": rows}
        target = out / "results" / f"{scenario['id']}.json"
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temp, target)  # 완전히 쓴 결과만 '완료'가 된다
        say(f"{scenario['id']}: HTTP {status}, {seconds}초, LLM {len(rows)}회, GPU {monitor.summary()}")
        return True
    finally:
        monitor.done.set()
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(15)
            except subprocess.TimeoutExpired:
                server.kill()
        sanitize(workdir / "server.log", repo)


def sanitize(path, repo):
    """서버 로그의 로컬 경로(사용자 이름 포함)를 지운다."""
    if path.exists():
        text = path.read_text(encoding="utf-8", errors="replace")
        path.write_text(text.replace(str(repo), "<repo>").replace(str(Path.home()), "~"), encoding="utf-8")


def single_instance():
    """GPU가 한 장이므로 측정은 동시에 하나만 실행한다. 프로세스가 끝나면 잠금은 자동으로 풀린다."""
    handle = (Path(tempfile.gettempdir()) / "exam-bench.lock").open("a")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("다른 측정이 실행 중입니다. 끝나거나 중단한 뒤 다시 실행하세요.")
    return handle


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("label", help="측정 이름 (예: baseline, after)")
    parser.add_argument("--repo", default=str(HERE.parents[1]))
    parser.add_argument("--out", help="기본값: <repo>/bench_results/<label>")
    parser.add_argument("--profile", choices=["minimal", "full"], default="minimal")
    parser.add_argument("--only", nargs="+", help="지정한 시나리오 ID만 실행")
    parser.add_argument("--limit", type=int, help="이번에 실행할 최대 개수 (예: 1)")
    parser.add_argument("--cool", type=int, default=60)
    parser.add_argument("--stop", type=int, default=87)
    parser.add_argument("--fake", action="store_true", help="GPU 없이 파이프라인만 점검")
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args()

    lock = single_instance()  # noqa: F841 - 실행이 끝날 때까지 열어 둔다
    repo = Path(args.repo).resolve()
    out =Path(args.out).resolve() if args.out else repo / "bench_results" / args.label
    (out / "results").mkdir(parents=True, exist_ok=True)
    settings = read_env(repo)
    gpu = Gpu(args.fake)
    config = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
    planned = config["profiles"][args.profile]
    wanted = args.only or planned
    if unknown := set(wanted) - {s["id"] for s in config["scenarios"]}:
        sys.exit(f"없는 시나리오: {', '.join(sorted(unknown))}")
    scenarios = [s for s in config["scenarios"] if s["id"] in wanted]

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:  # nohup 실행은 창을 닫아도 계속한다
        signal.signal(signal.SIGHUP, stop)
    try:
        check_meta(repo, out, settings, args.fake, args.allow_dirty, planned)
        todo = [s for s in scenarios if not (out / "results" / f"{s['id']}.json").exists()]
        batch = todo[:args.limit] if args.limit else todo
        say(f"전체 {len(scenarios)}개 중 완료 {len(scenarios) - len(todo)}개, 이번에 실행할 것 {len(batch)}개")
        for scenario in batch:
            for _ in range(3):
                say(f"{scenario['id']} 시작")
                if run_scenario(args, repo, out, gpu, settings, scenario):
                    break
            else:
                raise Abort("절전 감지가 반복됩니다. 절전 설정을 해제한 뒤 다시 실행하세요.")
        left = len(todo) - len(batch)
        say(f"남은 시나리오 {left}개. 식힌 뒤 같은 명령을 다시 실행하세요." if left else "측정을 마쳤습니다.")
    except Abort as e:
        say(str(e))
        sys.exit(2)
    except KeyboardInterrupt:
        say("중단했습니다. 같은 명령으로 이어서 실행할 수 있습니다.")
        sys.exit(130)
    finally:
        if not args.fake:
            unload(settings)


if __name__ == "__main__":
    main()
