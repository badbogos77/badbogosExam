"""
[학습] app/services/pdf_service.py — PDF 기출문제 로딩 및 검색 서비스

pypdf 라이브러리로 PDF 텍스트를 추출하고 키워드 매칭으로 관련 발췌를 반환합니다.
PDF 검색은 이 PC 안에서 이루어지며 이 파일은 질문을 외부로 보내지 않습니다.

두 가지 검색:
  - search_exam_content : 학습자료·퀴즈용. 챕터 키워드가 1개 이상 일치하는 발췌를 모읍니다.
  - search_evidence     : 챗봇용. 질문의 근거가 될 만한 발췌가 있는지 엄격하게 판정합니다.

검색 결과는 "관련 기출 지문"이며 답변이 맞다는 보증이 아닙니다.

캐싱: 서버 시작 시 preload() 가 모든 PDF를 읽어 600자 조각으로 만들어 둡니다.
"""

import math
import random
import re
import threading
from pathlib import Path
from typing import Dict, List, NamedTuple

from app.core.subjects import CHAPTERS, SUBJECTS, subject_name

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

# 챕터 키워드에서 제외할 조사·접속사와, 어디에나 나와 변별력이 없는 단어
CHAPTER_STOPWORDS = {
    "및", "의", "에", "에서", "을", "를", "이", "가", "은", "는", "과", "와", "로", "으로",
    "기본", "개념", "이해", "기술", "관리", "기타", "등", "개요", "종합", "최신", "트렌드",
}
# 질문에서 떼어낼 조사·어미 (긴 것부터)
QUESTION_SUFFIXES = sorted(
    "이란 란 은 는 이 가 을 를 의 에 에서 에게 와 과 로 으로 도 만 이며 에는 에서는 인가 인가요 "
    "인지 일까 하는 하기 하고 해줘 해주세요 적인 들 별".split(), key=len, reverse=True)
# 질문의 주제가 아닌 일반어
QUESTION_STOPWORDS = set(
    "이란 란 설명 설명해 알려 알려줘 해줘 주세요 해주세요 무엇 무엇인가 무엇인가요 뭐야 뭔가 어떤 어떻게 "
    "어때 대해 대한 관련 차이 차이점 방법 특징 종류 역할 의미 목적 주요 각각 각 단계 정리 예시 개념 내용 "
    "좋은 추천 비교 이유 경우 때 것 수 등 및 법".split())

MIN_COVERAGE = 0.6        # 챗봇 근거: 한 발췌가 검색어(희소성 가중치)의 이 비율 이상을 포함해야 함
MAX_EVIDENCE = 4          # 챗봇에 전달하는 발췌 수 (회차당 1개)
RARE_RATIO = 0.02         # 검색어가 하나일 때 '드문 단어'로 보는 조각 비율


class Chunk(NamedTuple):
    meta: dict
    text: str
    lower: str      # 영문 단어 단위 비교용
    compact: str    # 공백 제거 (PDF 줄바꿈으로 끊긴 한글 비교용)


_index: List[Chunk] = None
_index_lock = threading.Lock()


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


def preload() -> List[Chunk]:
    """
    모든 PDF를 읽어 검색용 조각 목록을 만듭니다 (한 번만 실행).
    서버 시작 때 백그라운드에서 호출하며, 그 전에 검색 요청이 오면 끝날 때까지 기다립니다.
    """
    global _index
    with _index_lock:
        if _index is None:
            _index = [
                Chunk(meta, text, text.lower(), re.sub(r"\s+", "", text.lower()))
                for meta in PDF_META
                for text in _split_chunks(_load_pdf_text(meta["filename"]))
            ]
    return _index


def _contains(chunk: Chunk, keyword: str) -> bool:
    """영문·숫자 키워드는 단어 단위로, 한글은 공백을 무시하고 비교합니다."""
    if keyword.isascii():
        return re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z])", chunk.lower) is not None
    return keyword in chunk.compact


def _weights(index: List[Chunk], keywords: list):
    """키워드별 (조각별 일치 여부, 희소성 가중치 IDF)"""
    found = {k: [_contains(c, k) for c in index] for k in keywords}
    idf = {k: math.log((len(index) + 1) / (sum(found[k]) + 1)) for k in keywords}
    return found, idf


def chapter_keywords(text: str) -> List[str]:
    """챕터명을 소문자로 바꾸고 공백·쉼표·괄호·슬래시 등에서 나눠 키워드를 만듭니다."""
    tokens = re.split(r"[^0-9a-z가-힣]+", text.lower())
    return list(dict.fromkeys(t for t in tokens if len(t) >= 2 and t not in CHAPTER_STOPWORDS))


def question_keywords(question: str) -> List[str]:
    """질문에서 조사와 일반어를 뺀 검색어를 뽑습니다."""
    keywords = []
    for token in re.findall(r"[0-9a-z]+|[가-힣]+", question.lower()):
        if not token.isascii():
            for suffix in QUESTION_SUFFIXES:
                if token.endswith(suffix) and len(token) - len(suffix) >= 2:
                    token = token[: -len(suffix)]
                    break
        if len(token) >= 2 and token not in QUESTION_STOPWORDS and token not in keywords:
            keywords.append(token)
    return keywords


# 검색어가 하나뿐일 때 인정하는 시험 용어 (과목명과 챕터명에서 추출)
DOMAIN_TERMS = {
    term
    for name in [s["name"] for s in SUBJECTS] + [c for chapters in CHAPTERS.values() for c in chapters]
    for term in question_keywords(name)
}


# 시험 용어 중 일상 질문에도 흔히 나와, 웹 검색 대상 판정에서는 빼는 단어
GENERIC_TERMS = set(
    "관리 기술 시스템 서비스 정보 데이터 처리 방식 구성 설계 분석 통합 모델 표준 지침 기준 원칙 구조 기반 발전 현황 "
    "동향 트렌드 최신 종합 일반 공공 기관 운영 개발 구축 사업 계획 수립 적용 평가 점검 활용 제공 자료 지원 가이드 "
    "법규 제도 절차 유형 항목 성능 품질 비용 일정 시간 조직 계약 자원 문서 환경 응용 이론 원리 기본".split())
WEB_TERMS = DOMAIN_TERMS - GENERIC_TERMS


def is_exam_related(keywords: list) -> bool:
    """검색어에 시험 용어가 있는지 판정합니다 (시험과 무관한 질문은 외부로 보내지 않기 위함)."""
    return any(
        k == term or (len(term) >= 3 and term in k)
        for k in keywords for term in WEB_TERMS
    )


def search_exam_content(
    subject: str,
    chapter: str,
    max_context_chars: int = 5000,
) -> Dict:
    """
    [학습] 학습자료·퀴즈용: 기출 PDF에서 챕터 관련 발췌를 모읍니다.

    처리 흐름:
      1. 챕터 키워드 추출 (챕터가 비면 과목의 챕터 3개를 무작위로 선택)
      2. 키워드가 1개 이상 일치하는 조각에 희소성 가중치 합으로 점수 부여
         (과목명 단어는 같은 점수일 때만 순서에 반영)
      3. 점수가 높은 회차부터 1조각씩 담아 여러 회차를 참고하고, 남는 공간에 2번째 조각 추가

    반환: {"context": "추출된 텍스트", "sources": [{"year": ..., "label": ...}]}
    """
    candidates = CHAPTERS.get(subject, [])
    chapters = [chapter] if chapter else random.sample(candidates, min(3, len(candidates)))
    keywords = list(dict.fromkeys(k for name in chapters for k in chapter_keywords(name)))
    if not keywords:
        return {"context": "", "sources": []}

    index = preload()
    found, idf = _weights(index, keywords)
    subject_words = chapter_keywords(subject_name(subject))
    by_year: Dict[int, list] = {}
    for i, chunk in enumerate(index):
        score = sum(idf[k] for k in keywords if found[k][i])
        if score > 0:
            tie = sum(_contains(chunk, word) for word in subject_words)
            by_year.setdefault(chunk.meta["year"], []).append(((score, tie), chunk))
    for items in by_year.values():
        items.sort(key=lambda x: x[0], reverse=True)
    ranked = sorted(by_year, key=lambda year: (by_year[year][0][0], year), reverse=True)

    blocks: Dict[int, list] = {}
    total = 0
    for rank in (0, 1):  # 회차별 첫 조각을 먼저 담고, 그다음 두 번째 조각
        for year in ranked:
            if len(by_year[year]) <= rank or (rank and year not in blocks):
                continue
            text = by_year[year][rank][1].text
            if total + len(text) > max_context_chars:
                continue
            blocks.setdefault(year, []).append(text)
            total += len(text)

    context_parts, sources = [], []
    for year in ranked:
        if year not in blocks:
            continue
        exam = by_year[year][0][1].meta["exam"]
        label = f"{year}년 제{exam}회"
        context_parts.append(f"[{label} 기출문제]\n" + "\n".join(blocks[year]))
        sources.append({"year": year, "exam": exam, "label": label, "title": f"{label} 기출문제", "url": ""})

    return {"context": "\n\n".join(context_parts), "sources": sources}


def search_evidence(question: str) -> Dict:
    """
    [학습] 챗봇용: 질문의 근거가 될 기출 발췌가 있는지 서버가 판정합니다.

    "근거 있음" 조건 (애매하면 없음):
      - 한 조각이 검색어(희소성 가중치)의 60% 이상을 포함
      - 검색어가 여러 개면 2개 이상 일치
      - 1개뿐이면 시험 용어(DOMAIN_TERMS)이거나, 3자 이상이면서 기출에 드물게 나오는 단어

    반환: {"found": bool, "keywords": [...], "sources": [{"year", "label", "keywords", "excerpt"}]}
    """
    keywords = question_keywords(question)
    result = {"found": False, "keywords": keywords, "sources": []}
    if not keywords:
        return result

    index = preload()
    found, idf = _weights(index, keywords)
    total = sum(idf.values())
    if total <= 0:
        return result

    best: Dict[int, tuple] = {}
    for i, chunk in enumerate(index):
        matched = [k for k in keywords if found[k][i]]
        if not matched:
            continue
        if len(keywords) > 1:
            strong = len(matched) >= 2
        else:
            only = keywords[0]
            strong = only in DOMAIN_TERMS or (len(only) >= 3 and sum(found[only]) <= len(index) * RARE_RATIO)
        coverage = sum(idf[k] for k in matched) / total
        year = chunk.meta["year"]
        if strong and coverage >= MIN_COVERAGE and (year not in best or coverage > best[year][0]):
            best[year] = (coverage, chunk, matched)

    for year, (_, chunk, matched) in sorted(
        best.items(), key=lambda x: (x[1][0], x[0]), reverse=True
    )[:MAX_EVIDENCE]:
        result["sources"].append({
            "year": year,
            "label": f"{year}년 제{chunk.meta['exam']}회",
            "keywords": matched,
            "excerpt": chunk.text.strip(),
        })
    result["found"] = bool(result["sources"])
    return result


def confidence_for(count: int) -> Dict:
    """참고한 기출 회차 수를 화면 표시용 값으로 바꿉니다. (일치 정도이며 정확도가 아님)"""
    level = "자료 없음" if count == 0 else "낮음" if count <= 2 else "보통" if count <= 4 else "높음"
    return {
        "score": round(min(count / 5, 1.0), 2),
        "level": level,
        "label": f"기출 {count}개 회차 참조" if count else "근거 자료 없음",
        "sources_count": count,
    }
