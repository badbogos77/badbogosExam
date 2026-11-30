"""
[학습] app/models/llm_schemas.py — LLM 구조화 출력 스키마

Ollama의 format 파라미터에 이 모델의 JSON 스키마를 넘기면 모델은 그 형태로만 생성합니다.
gemma3:4b에서 확인한 범위:
  - 강제됨   : Literal(enum), 배열 길이(min_length/max_length), 중첩 객체, 필드 생성 순서
  - 강제 안 됨: 숫자 범위(ge/le) → 응답을 받은 뒤 Pydantic 검증에서 걸러집니다

필드는 선언한 순서대로 생성되므로, 먼저 생각해야 하는 값(해설)을 정답보다 앞에 둡니다.
"""

from typing import List, Literal

from pydantic import BaseModel, Field, create_model


class QuizItem(BaseModel):
    question: str
    options: List[str] = Field(min_length=4, max_length=4)
    explanation: str
    answer_text: str                      # 정답 보기의 문장 (correct_answer 검증용, 저장하지 않음)
    correct_answer: Literal[0, 1, 2, 3]
    source_label: str
    key_summary: str


def quiz_batch(count: int):
    """문제를 정확히 count개 담는 객체 스키마를 만듭니다."""
    return create_model("QuizBatch", questions=(List[QuizItem], Field(min_length=count, max_length=count)))


class Example(BaseModel):
    question: str
    answer: str


class ExampleSet(BaseModel):
    examples: List[Example] = Field(min_length=3, max_length=3)


class ConceptList(BaseModel):
    concepts: List[str] = Field(min_length=5, max_length=15)


class WeakTopicList(BaseModel):
    weak_topics: List[str] = Field(min_length=1, max_length=10)


class HallucinationMetric(BaseModel):
    score: float = Field(ge=0, le=1)
    unsupported_claims: List[str] = Field(max_length=3)
    supported_evidence: List[str] = Field(max_length=3)
    assessment: str


class DocumentRelevanceMetric(BaseModel):
    score: float = Field(ge=0, le=1)
    useful_snippets: List[str] = Field(max_length=3)
    irrelevant_reason: str
    assessment: str


class AnswerRelevanceMetric(BaseModel):
    score: float = Field(ge=0, le=1)
    covered_aspects: List[str] = Field(max_length=3)
    missing_aspects: List[str] = Field(max_length=3)
    assessment: str


class EvaluationResult(BaseModel):
    """참고 자료가 있을 때의 평가"""
    hallucination: HallucinationMetric
    document_relevance: DocumentRelevanceMetric
    answer_relevance: AnswerRelevanceMetric


class AnswerOnlyEvaluation(BaseModel):
    """참고 자료가 없을 때의 평가 (나머지 항목은 서버가 N/A로 채움)"""
    answer_relevance: AnswerRelevanceMetric
