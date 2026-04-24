"""
[학습] app/core/prompts/evaluation_prompts.py — RAG 답변 품질 평가 프롬프트

LLM-as-a-Judge 패턴: LLM을 평가자로 사용해 다른 LLM의 답변 품질을 측정합니다.

두 가지 평가 프롬프트:
  1. EVALUATION_PROMPT         : 검색 컨텍스트가 있을 때 (3가지 평가)
  2. NO_CONTEXT_EVALUATION_PROMPT: 검색 없이 순수 LLM 지식만 사용할 때 (답변관련성만)

평가 3가지:
  할루시네이션 (Hallucination):
    - 답변에 근거 없는 주장이 있는지
    - score 0.0 = 완전히 근거 있음, 1.0 = 모두 근거 없음 (낮을수록 좋음)
  문서 관련성 (Document Relevance):
    - 검색 자료가 질문과 관련 있는지
    - score 1.0 = 완전 관련, 0.0 = 전혀 무관 (높을수록 좋음)
  답변 관련성 (Answer Relevance):
    - 답변이 질문을 충실히 해결하는지
    - score 1.0 = 완벽, 0.0 = 동떨어진 답변 (높을수록 좋음)

응답 형식: JSON만 (앞뒤 텍스트 없이)
  → evaluation_service.py에서 { } 구간을 추출해 파싱합니다.
"""

EVALUATION_PROMPT = """
당신은 RAG(검색 증강 생성) 시스템 품질 평가 전문 심사위원입니다.
아래 세 가지 항목을 정밀하게 평가하고 **반드시 JSON 형식으로만** 응답하세요.

==========================================================
[원본 질문]
{question}

[검색된 참고 자료]
{context}

[AI 생성 답변]
{answer}
==========================================================

## 평가 항목

### 1. 할루시네이션 검사 (Hallucination Detection)
답변에 포함된 핵심 주장들이 검색 자료에 의해 뒷받침되는지 확인합니다.
- score 0.0 → 모든 주장이 검색 자료로 완전히 뒷받침됨 (할루시네이션 없음)
- score 0.5 → 일부 주장에 근거 있음, 일부는 없음
- score 1.0 → 대부분 근거 없이 생성된 내용 (심각한 할루시네이션)

평가 시 주의사항:
- 정보처리감리사 분야의 일반적 사실(정의·개념)은 자료 없어도 정상
- 구체적 수치·연도·사례·특정 법조문 등은 검색 자료 근거 필요
- 자료에 없다고 무조건 할루시네이션이 아님 (LLM 사전 지식도 유효)

### 2. 문서 관련성 (Document Relevance)
검색된 참고 자료가 질문을 해결하는 데 실제로 유용한지 평가합니다.
- score 1.0 → 검색 자료가 질문과 완전히 관련, 핵심 정보 포함
- score 0.5 → 부분적으로 관련, 일부만 유용
- score 0.0 → 검색 자료가 질문과 전혀 무관 (검색 실패)

### 3. 답변 관련성 (Answer Relevance)
생성된 답변이 원본 질문을 얼마나 충실하게 해결하는지 평가합니다.
- score 1.0 → 질문의 모든 측면을 완벽하게 다룸
- score 0.5 → 질문의 핵심은 다루나 일부 누락
- score 0.0 → 질문과 동떨어진 답변

==========================================================
**다음 JSON 형식으로만 응답하세요 (앞뒤 텍스트 없이 JSON만 출력):**

{{
  "hallucination": {{
    "score": 0.0,
    "unsupported_claims": ["근거 없는 구체적 주장 (있을 경우만)"],
    "supported_evidence": ["검색 자료로 확인된 주요 사실"],
    "assessment": "한 줄 평가 요약"
  }},
  "document_relevance": {{
    "score": 0.0,
    "useful_snippets": ["유용한 자료의 핵심 내용 요약 (최대 3개)"],
    "irrelevant_reason": "관련 없는 자료가 있을 경우 이유",
    "assessment": "한 줄 평가 요약"
  }},
  "answer_relevance": {{
    "score": 0.0,
    "covered_aspects": ["답변이 잘 다룬 측면 (최대 3개)"],
    "missing_aspects": ["답변에서 누락된 중요 포인트 (있을 경우만)"],
    "assessment": "한 줄 평가 요약"
  }}
}}
"""

NO_CONTEXT_EVALUATION_PROMPT = """
당신은 AI 답변 품질 평가 전문가입니다.
검색 자료 없이 답변-질문 관련성만 평가합니다.

[원본 질문]
{question}

[AI 생성 답변]
{answer}

답변이 질문을 얼마나 충실하게 해결하는지만 평가하세요.
(검색 자료가 없으므로 할루시네이션 및 문서 관련성은 N/A 처리)

**JSON 형식으로만 응답:**
{{
  "hallucination": {{
    "score": null,
    "unsupported_claims": [],
    "supported_evidence": [],
    "assessment": "검색 자료 없음 — 할루시네이션 검사 불가"
  }},
  "document_relevance": {{
    "score": null,
    "useful_snippets": [],
    "irrelevant_reason": "",
    "assessment": "검색 자료 없음 — 문서 관련성 검사 불가"
  }},
  "answer_relevance": {{
    "score": 0.0,
    "covered_aspects": ["답변이 잘 다룬 측면"],
    "missing_aspects": ["누락된 포인트"],
    "assessment": "한 줄 평가 요약"
  }}
}}
"""
