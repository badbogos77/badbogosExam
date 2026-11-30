"""
[학습] app/models/schemas.py — Pydantic 데이터 검증 스키마

Pydantic의 BaseModel을 상속해 요청/응답 데이터의 구조와 타입을 정의합니다.
FastAPI는 이 스키마를 사용해:
  1. 요청 JSON을 자동으로 파싱하고 타입을 검증합니다.
  2. OpenAPI(Swagger) 문서를 자동으로 생성합니다.
  3. 응답 데이터를 직렬화(Python 객체 → JSON)합니다.

SQLAlchemy 모델(database.py)과의 차이:
  - SQLAlchemy 모델: DB 테이블 구조 정의 (ORM)
  - Pydantic 스키마: HTTP 요청/응답 데이터 구조 정의 (직렬화/검증)
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


class QuizQuestion(BaseModel):
    """
    [학습] 단일 퀴즈 문제의 데이터 구조
    LangGraph가 생성한 문제 JSON이 이 구조와 일치해야 합니다.

    correct_answer: 0~3의 정수 (options 리스트의 인덱스)
    tags: 기본값이 []이므로 없어도 오류 없음
    """
    id: str
    question: str
    options: List[str]         # 보기 4개 (["보기1", "보기2", "보기3", "보기4"])
    correct_answer: int        # 0-based 인덱스
    explanation: str
    difficulty: str
    chapter: str
    tags: List[str] = []


class QuizGenerateRequest(BaseModel):
    """
    [학습] 퀴즈 생성 요청 스키마
    POST /api/quiz/generate 의 요청 바디(body)를 파싱합니다.

    Optional[str] = None → 보내지 않으면 None 으로 처리됩니다
    """
    subject: str
    chapter: Optional[str] = None
    num_questions: int = Field(10, ge=1, le=30)   # 묶음 생성이 끝없이 반복되지 않게 화면 범위로 제한
    difficulty: str = "medium"


class QuizBankRequest(BaseModel):
    """저장된 문제를 골라 시험을 만드는 요청 (chapter, difficulty 가 없으면 전체)"""
    subject: str
    chapter: Optional[str] = None
    difficulty: Optional[str] = None
    num_questions: int = Field(10, ge=1, le=30)


class QuestionDeleteRequest(BaseModel):
    """저장된 문제 삭제 요청 (문제 본문으로 같은 문제를 찾습니다)"""
    question: str = Field(min_length=1, max_length=4000)


class QuizSubmitRequest(BaseModel):
    """퀴즈 답안 제출 요청 (quiz_id로 퀴즈를 찾아 채점합니다)"""
    quiz_id: str
    answers: List[dict]       # [{"selected": 2}, {"selected": 0}, ...]


class WrongAnswerCreate(BaseModel):
    """오답 노트 직접 생성 요청 (퀴즈 제출 자동 생성과 별개)"""
    question_id: str
    subject: str
    chapter: str
    question_text: str
    options: List[str] = []
    selected_answer: int
    correct_answer: int
    explanation: str
    source_label: str = ""
    key_summary: str = ""


class WrongAnswerResponse(BaseModel):
    """
    [학습] 오답 노트 응답 스키마
    DB에서 읽은 WrongAnswer ORM 객체를 이 스키마로 변환해 JSON으로 반환합니다.

    class Config:
        from_attributes = True  →  ORM 객체의 속성에서 값을 읽어올 수 있게 합니다.
        (구 버전 Pydantic의 orm_mode=True 와 동일한 역할)
    """
    id: str
    question_id: str
    subject: str
    chapter: str
    question_text: str
    selected_answer: int
    correct_answer: int
    explanation: str
    review_count: int
    is_resolved: bool
    created_at: datetime

    class Config:
        from_attributes = True   # SQLAlchemy ORM 객체에서 직접 읽기 허용


class StudyOrganizeRequest(BaseModel):
    """학습자료 정리 요청 (LangGraph Study Organizer 트리거)"""
    subject: str
    chapter: str
    past_exams: List[dict] = []   # 기출문제 데이터 (선택적 추가 컨텍스트)


class ChatRequest(BaseModel):
    """챗봇 질문 요청"""
    question: str
    subject: Optional[str] = None     # 현재 공부 중인 과목 (컨텍스트용)
    session_id: Optional[str] = None  # 대화 이력 식별 (현재 미구현)
    web_search: bool = False          # 화면에서 허용한 경우에만 외부 웹 검색


class DashboardStats(BaseModel):
    """대시보드 통계 응답 (StatsService에서 계산해 반환)"""
    total_study_time: int = 0          # 총 학습 시간 (분)
    quiz_attempts: int = 0             # 총 퀴즈 응시 횟수
    correct_rate: float = 0.0          # 평균 정답률 (%)
    streak_days: int = 0               # 연속 학습일 (현재 미구현)
    weak_subjects: List[str] = []      # 취약 과목 상위 3개


class AnalyzeResponse(BaseModel):
    """LangGraph Analysis Agent의 분석 결과 응답"""
    total_analyzed: int
    patterns: List[str]       # 오답 패턴 분석 결과 리스트
    weak_topics: List[str]    # 취약 주제 리스트
    study_plan: str           # 5일 학습 계획 마크다운
