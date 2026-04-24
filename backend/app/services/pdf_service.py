"""
[학습] app/services/pdf_service.py — PDF 기출문제 로딩 및 키워드 검색 서비스

pypdf 라이브러리로 PDF 텍스트를 추출하고 키워드 매칭으로 관련 내용을 반환합니다.
Tavily 웹 검색 대신 로컬 PDF를 사용해 오프라인에서도 작동하며 API 비용을 절감합니다.

검색 알고리즘:
  1. PDF 전문을 600자 청크(chunk)로 분할합니다.
  2. 각 청크에 키워드가 몇 개 포함됐는지 점수를 계산합니다.
  3. 점수가 높은 청크를 선택해 컨텍스트로 반환합니다.
  4. 최신 연도 기출을 우선 정렬합니다.

캐싱: _text_cache 딕셔너리로 한 번 읽은 PDF를 메모리에 보관합니다.
  (PDF 읽기는 느리므로 동일 파일을 두 번 이상 읽지 않습니다)
"""

from pathlib import Path
from typing import Dict, List

# [학습] Path(__file__) = 현재 파일의 절대 경로
# .parent.parent.parent = 세 단계 위 디렉터리 → 프로젝트 루트
DOCS_DIR = Path(__file__).parent.parent.parent / "data" / "docs"

# 2015~2025년 11개 기출 PDF 메타데이터 목록
PDF_META = [
    {"year": 2015, "exam": 16, "filename": "2015년(제16회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2016, "exam": 17, "filename": "2016년(제17회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2017, "exam": 18, "filename": "2017년(제18회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2018, "exam": 19, "filename": "2018년(제19회)정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2019, "exam": 20, "filename": "2019년(제20회)정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2020, "exam": 21, "filename": "2020년(제21회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2021, "exam": 22, "filename": "2021년(제22회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2022, "exam": 23, "filename": "2022년(제23회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2023, "exam": 24, "filename": "2023년(제24회) 정보시스템 감리사 필기시험 문제 및 답안.pdf"},
    {"year": 2024, "exam": 25, "filename": "2024년(제25회) 감리사 자격검정 필기시험 문제-A형.pdf"},
    {"year": 2025, "exam": 26, "filename": "2025년 감리사 자격검정 필기시험 문제-A형(답포함).pdf"},
]

# [학습] 파일명 → 전문 텍스트 캐시 (프로세스 생존 동안 유지)
_text_cache: Dict[str, str] = {}

# 검색 키워드에서 제외할 한국어 불용어(stopwords) — 의미 없는 조사/접속사
STOPWORDS = {"및", "의", "에", "에서", "을", "를", "이", "가", "은", "는", "과", "와", "로", "으로"}


def _load_pdf_text(filename: str) -> str:
    """
    [학습] PDF 파일을 읽어 전체 텍스트를 반환합니다.

    캐시 우선 확인 → 없으면 pypdf로 읽기 → 캐시에 저장 순서입니다.
    pypdf의 PdfReader로 각 페이지의 텍스트를 추출해 줄바꿈으로 합칩니다.
    파일이 없거나 읽기 실패 시 빈 문자열을 반환합니다 (예외 대신 빈 결과 반환).
    """
    if filename in _text_cache:
        return _text_cache[filename]   # 캐시 히트 → 즉시 반환
    pdf_path = DOCS_DIR / filename
    if not pdf_path.exists():
        _text_cache[filename] = ""    # 파일 없음을 캐시에 기록 (재시도 방지)
        return ""
    try:
        import pypdf
        reader = pypdf.PdfReader(str(pdf_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages)
    except Exception:
        text = ""
    _text_cache[filename] = text
    return text


def _build_keywords(subject: str, chapter: str) -> List[str]:
    """
    [학습] 검색 키워드를 추출합니다.

    subject + chapter 문자열에서:
    1. 괄호를 공백으로 치환해 토큰화를 단순화합니다.
    2. 공백으로 분리해 단어(토큰) 목록을 만듭니다.
    3. 2글자 미만이거나 불용어인 토큰을 제거합니다.
    """
    raw = (subject + " " + chapter).replace("(", " ").replace(")", " ")
    tokens = raw.split()
    return [t for t in tokens if len(t) >= 2 and t not in STOPWORDS]


def _score_chunk(chunk: str, keywords: List[str]) -> int:
    """
    [학습] 텍스트 청크의 키워드 매칭 점수를 계산합니다.

    .lower()로 대소문자를 무시하고, 키워드가 포함된 개수를 반환합니다.
    점수가 높을수록 관련성이 높은 청크입니다.
    """
    lower = chunk.lower()
    return sum(1 for kw in keywords if kw in lower)


def _split_chunks(text: str, size: int = 600, overlap: int = 100) -> List[str]:
    """
    [학습] 긴 텍스트를 오버랩이 있는 청크로 분할합니다.

    size=600: 각 청크의 최대 문자 수
    overlap=100: 인접 청크 간 겹치는 문자 수 (문맥 연속성 유지)

    예) size=10, overlap=3 이면:
      텍스트 "0123456789AB" → ["0123456789", "7890AB"]
      (start += size - overlap = 7 씩 이동)
    """
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start: start + size])
        start += size - overlap   # 다음 청크 시작 위치 (overlap만큼 뒤로 겹침)
    return chunks


def search_exam_content(
    subject: str,
    chapter: str,
    max_context_chars: int = 5000,
) -> Dict:
    """
    [학습] 기출 PDF에서 subject/chapter 관련 내용을 추출합니다.

    처리 흐름:
      1. 키워드 추출 (subject + chapter → 단어 목록)
      2. 각 PDF를 순회하며 청크 단위로 키워드 점수 계산
      3. 점수 ≥ 2인 청크만 선택해 상위 2개 보관
      4. 최신 연도 우선 정렬
      5. 총 문자 수가 max_context_chars를 넘지 않을 때까지 블록 추가

    반환: {"context": "추출된 텍스트", "sources": [{"year": ..., "label": ...}]}
    """
    keywords = _build_keywords(subject, chapter)
    if not keywords:
        return {"context": "", "sources": []}

    matched: List[Dict] = []

    for meta in PDF_META:
        text = _load_pdf_text(meta["filename"])
        if not text:
            continue
        chunks = _split_chunks(text)
        # 점수를 함께 계산한 (청크, 점수) 튜플 리스트
        scored = [(c, _score_chunk(c, keywords)) for c in chunks]
        # 점수가 2 이상인 관련 청크만 필터링
        scored = [(c, s) for c, s in scored if s >= 2]
        # 점수 내림차순 정렬 (높은 점수 = 더 관련성 높은 청크 우선)
        scored.sort(key=lambda x: x[1], reverse=True)
        if scored:
            matched.append({
                "year": meta["year"],
                "exam": meta["exam"],
                "label": f"{meta['year']}년 제{meta['exam']}회",
                "chunks": [c for c, _ in scored[:2]],  # 상위 2개 청크만 사용
            })

    # 최신 연도 우선 정렬 (2025 → 2015 순)
    matched.sort(key=lambda x: x["year"], reverse=True)

    context_parts, sources = [], []
    total = 0  # 누적 문자 수

    for r in matched:
        header = f"[{r['label']} 기출문제]"
        body = "\n".join(r["chunks"][:2])
        block = f"{header}\n{body}"
        # max_context_chars를 초과하면 이 연도부터는 추가하지 않음
        if total + len(block) > max_context_chars:
            break
        context_parts.append(block)
        sources.append({
            "year": r["year"],
            "exam": r["exam"],
            "label": r["label"],
            "title": f"{r['label']} 기출문제",
            "url": "",
        })
        total += len(block)

    return {
        "context": "\n\n".join(context_parts),
        "sources": sources,
    }
