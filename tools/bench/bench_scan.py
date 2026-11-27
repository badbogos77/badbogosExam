#!/usr/bin/env python3
"""커밋하기 전에 파일에 민감한 내용이 있는지 검사한다.

    python3 tools/bench/bench_scan.py bench_results/baseline tools/bench docs/stage2-benchmark.md

'차단' 항목이 있으면 종료 코드 1. '참고' 항목은 사람이 확인한다(기출 지문의 IP 주소 등).
패턴 검색이므로 모든 형태를 찾지는 못한다. 찾은 값은 가려서 출력한다.
"""

import getpass
import re
import socket
import subprocess
import sys
from pathlib import Path

BLOCK = {
    "API 키": r"sk-[A-Za-z0-9_-]{16,}|ctx7sk-[A-Za-z0-9-]{8,}|tvly-[A-Za-z0-9-]{16,}|lsv2_[A-Za-z0-9_]{16,}"
             r"|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}",
    "개인 키": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "비밀번호/토큰 값": r"(?i)(password|passwd|secret|api[_-]?key|access[_-]?token)[\"']?\s*[:=]\s*[\"'][^\"'\s]{6,}[\"']",
    "URL 속 계정": r"[a-z][a-z0-9+.-]*://[^/\s:@\"']+:[^/\s@\"']+@",
    "이메일": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}",
    "휴대전화": r"(?<!\d)01[016789][- ]?\d{3,4}[- ]?\d{4}(?!\d)",
    "주민등록번호 형태": r"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)",
    "사용자 폴더 경로": r"/home/[A-Za-z0-9._-]+/|/mnt/[a-z]/Users/[^/\s\"']+|[A-Za-z]:\\\\?Users\\\\?[^\\\s\"']+",
}
INFO = {"IP 주소(루프백 제외)": r"(?<![\d.])(?!127\.|0\.0\.0\.0)(\d{1,3}\.){3}\d{1,3}(?![\d.])"}


def local_identity():
    """이 PC의 사용자 이름, 호스트 이름, Git 이메일 (값은 저장하지 않는다)."""
    values = {"PC 사용자 이름": getpass.getuser(), "호스트 이름": socket.gethostname()}
    email = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True).stdout.strip()
    values["Git 이메일"] = email
    return {k: r"(?i)(?<![A-Za-z0-9])" + re.escape(v) + r"(?![A-Za-z0-9])" for k, v in values.items() if len(v) >= 4}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    files = []
    for arg in sys.argv[1:]:
        path = Path(arg)
        if not path.exists():
            sys.exit(f"없는 경로: {arg}")
        files += [p for p in ([path] if path.is_file() else sorted(path.rglob("*")))
                  if p.is_file() and "__pycache__" not in p.parts]
    block = {**BLOCK, **local_identity()}
    hits = {"차단": [], "참고": []}
    for file in files:
        text = file.read_bytes().decode("utf-8", errors="ignore")
        for level, rules in (("차단", block), ("참고", INFO)):
            for name, pattern in rules.items():
                for m in re.finditer(pattern, text):
                    line = text.count("\n", 0, m.start()) + 1
                    hits[level].append(f"{file}:{line}  [{name}]  {m.group(0)[:3]}***")
    for level, found in hits.items():
        print(f"{level}: {len(found)}건")
        for row in found[:30]:
            print("  " + row)
        if len(found) > 30:
            print(f"  ... 외 {len(found) - 30}건")
    print(f"검사한 파일 {len(files)}개")
    sys.exit(1 if hits["차단"] else 0)


if __name__ == "__main__":
    main()
