"""PDF 기출문제 로딩 및 검색 서비스 (Tavily 대체)"""
from pathlib import Path
from typing import Dict, List

DOCS_DIR = Path(__file__).parent.parent.parent / "data" / "docs"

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

_text_cache: Dict[str, str] = {}

STOPWORDS = {"및", "의", "에", "에서", "을", "를", "이", "가", "은", "는", "과", "와", "로", "으로"}


def _load_pdf_text(filename: str) -> str:
    if filename in _text_cache:
        return _text_cache[filename]
    pdf_path = DOCS_DIR / filename
    if not pdf_path.exists():
        _text_cache[filename] = ""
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
    raw = (subject + " " + chapter).replace("(", " ").replace(")", " ")
    tokens = raw.split()
    return [t for t in tokens if len(t) >= 2 and t not in STOPWORDS]


def _score_chunk(chunk: str, keywords: List[str]) -> int:
    lower = chunk.lower()
    return sum(1 for kw in keywords if kw in lower)


def _split_chunks(text: str, size: int = 600, overlap: int = 100) -> List[str]:
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start: start + size])
        start += size - overlap
    return chunks


def search_exam_content(
    subject: str,
    chapter: str,
    max_context_chars: int = 5000,
) -> Dict:
    """기출 PDF에서 subject/chapter 관련 내용을 추출합니다."""
    keywords = _build_keywords(subject, chapter)
    if not keywords:
        return {"context": "", "sources": []}

    matched: List[Dict] = []

    for meta in PDF_META:
        text = _load_pdf_text(meta["filename"])
        if not text:
            continue
        chunks = _split_chunks(text)
        scored = [(c, _score_chunk(c, keywords)) for c in chunks]
        scored = [(c, s) for c, s in scored if s >= 2]
        scored.sort(key=lambda x: x[1], reverse=True)
        if scored:
            matched.append({
                "year": meta["year"],
                "exam": meta["exam"],
                "label": f"{meta['year']}년 제{meta['exam']}회",
                "chunks": [c for c, _ in scored[:2]],
            })

    # 최신 연도 우선 정렬
    matched.sort(key=lambda x: x["year"], reverse=True)

    context_parts, sources = [], []
    total = 0

    for r in matched:
        header = f"[{r['label']} 기출문제]"
        body = "\n".join(r["chunks"][:2])
        block = f"{header}\n{body}"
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
