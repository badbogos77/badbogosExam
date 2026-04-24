"""
[학습] app/models/database.py — SQLAlchemy ORM 모델 및 DB 초기화

SQLAlchemy ORM(Object Relational Mapper)을 사용해 Python 클래스로 DB 테이블을 정의합니다.
ORM의 핵심: SQL을 직접 쓰지 않고 Python 객체를 다루면 ORM이 SQL로 변환합니다.

주요 개념:
  - engine: DB 연결 객체 (실제 드라이버와 통신)
  - SessionLocal: 트랜잭션 단위의 DB 세션 팩토리
  - Base: 모든 ORM 모델이 상속하는 기반 클래스
"""

from sqlalchemy import (
    create_engine, Column, String, Integer, Float,
    Boolean, DateTime, Text, JSON, text,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime
import os

# [학습] 환경변수에서 DB URL 읽기 (없으면 로컬 SQLite 사용)
# SQLite URL 형식: sqlite:///상대경로 또는 sqlite:////절대경로
# PostgreSQL URL 형식: postgresql://user:pw@host:5432/dbname
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/app.db")

# SQLite 파일을 저장할 디렉터리를 미리 생성합니다
os.makedirs("data", exist_ok=True)

# [학습] create_engine = DB 연결 풀을 생성합니다
# check_same_thread=False → SQLite는 기본적으로 한 스레드에서만 사용 가능한데,
# FastAPI의 async 환경에서는 여러 스레드/코루틴이 접근하므로 이 제한을 해제합니다.
# (PostgreSQL 등 다른 DB는 이 옵션이 필요 없습니다)
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
)

# [학습] sessionmaker = DB 세션 클래스를 만드는 팩토리입니다
# autocommit=False → 명시적으로 commit()을 호출해야 변경사항이 반영됩니다
# autoflush=False  → commit/query 전에 자동으로 flush하지 않습니다
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# [학습] declarative_base() = 모든 ORM 모델이 상속할 기반 클래스를 생성합니다
# Base를 상속하면 해당 클래스가 DB 테이블과 매핑됩니다
Base = declarative_base()


class QuizAttempt(Base):
    """
    [학습] 퀴즈 응시 기록 테이블
    사용자가 퀴즈를 제출할 때마다 한 행이 추가됩니다.

    Column 타입 설명:
    - String: VARCHAR (문자열, 최대 길이 제한 없음)
    - Integer: 정수
    - Float: 부동소수점 (점수 등에 사용)
    - DateTime: 날짜+시간 (Python datetime 객체로 자동 변환)
    - default=datetime.utcnow: 레코드 생성 시 자동으로 현재 UTC 시각 설정
    """
    __tablename__ = "quiz_attempts"   # 실제 DB 테이블명
    id = Column(String, primary_key=True)           # quiz UUID
    subject = Column(String)                         # 과목 ID (예: "audit")
    chapter = Column(String, nullable=True)          # 챕터 이름
    difficulty = Column(String)                      # 난이도 ("easy"/"medium"/"hard")
    total_questions = Column(Integer)                # 총 문제 수
    correct_count = Column(Integer, default=0)       # 정답 개수
    score = Column(Float, default=0.0)               # 점수 (0.0 ~ 100.0)
    time_spent = Column(Integer, default=0)          # 소요 시간 (초)
    created_at = Column(DateTime, default=datetime.utcnow)


class WrongAnswer(Base):
    """
    [학습] 오답 노트 테이블
    퀴즈 제출 시 오답인 문제만 이 테이블에 저장됩니다.

    - options: JSON 타입 → Python list를 자동으로 JSON 문자열로 직렬화/역직렬화합니다
    - is_resolved: 복습 완료 표시
    - is_important: 중요 표시 (사용자가 수동으로 설정)
    """
    __tablename__ = "wrong_answers"
    id = Column(String, primary_key=True)
    question_id = Column(String)                     # 원본 문제 ID
    subject = Column(String)                         # 과목
    chapter = Column(String)                         # 챕터
    question_text = Column(Text)                     # 문제 내용 (긴 텍스트)
    options = Column(JSON, default=list)             # 4지선다 보기 목록
    selected_answer = Column(Integer)                # 사용자가 선택한 답 (0~3)
    correct_answer = Column(Integer)                 # 정답 인덱스 (0~3)
    explanation = Column(Text)                       # 해설 (긴 텍스트)
    source_label = Column(String, default="")        # 기출 출처 (예: "2024년 제25회")
    key_summary = Column(Text, default="")           # 핵심 개념 요약
    review_count = Column(Integer, default=0)        # 복습 횟수
    is_resolved = Column(Boolean, default=False)     # 완료 처리 여부
    is_important = Column(Boolean, default=False)    # 중요 표시 여부
    created_at = Column(DateTime, default=datetime.utcnow)


class StudyMaterial(Base):
    """
    [학습] 학습자료 테이블
    LangGraph Study Organizer가 생성한 정리 자료를 저장합니다.

    content를 JSON 타입으로 저장해 구조화된 데이터를 그대로 보관합니다.
    (summary, key_concepts, examples, organized_content 등이 중첩 딕셔너리로 저장)
    """
    __tablename__ = "study_materials"
    id = Column(String, primary_key=True)
    subject = Column(String)
    chapter = Column(String)
    content = Column(JSON)                           # 정리된 학습 내용 전체
    bookmarked = Column(Boolean, default=False)      # 북마크 여부
    created_at = Column(DateTime, default=datetime.utcnow)


class QuizSession(Base):
    """
    [학습] 퀴즈 세션 영속 캐시 (서버 재시작 내성)

    LangGraph가 생성한 퀴즈를 DB에 저장합니다.
    이전에는 _quiz_cache: dict(인메모리)를 사용했으나 서버 재시작 시 소실되어
    DB 저장 방식으로 변경했습니다.

    questions를 JSON 타입으로 저장해 List[dict] 형태를 그대로 보관합니다.
    """
    __tablename__ = "quiz_sessions"
    id = Column(String, primary_key=True)            # quiz UUID
    subject = Column(String)
    chapter = Column(String, nullable=True)
    questions = Column(JSON)                         # 문제 목록 전체 (List[dict])
    time_limit = Column(Integer, default=900)        # 제한 시간 (초, 기본 15분)
    created_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    """
    [학습] DB 세션 의존성 주입 함수 (FastAPI Depends 패턴)

    yield로 세션을 반환하면 FastAPI가 요청 후 finally 블록을 자동 실행합니다.
    try/finally 구조로 예외가 발생해도 세션이 반드시 닫힙니다.

    사용법:
      @router.get("/endpoint")
      async def endpoint(db: Session = Depends(get_db)):
          db.query(...)
    """
    db = SessionLocal()
    try:
        yield db       # 이 시점에 라우터 함수가 실행됩니다
    finally:
        db.close()     # 요청 완료 후 항상 실행


# [학습] 증분 스키마 마이그레이션 목록
# Base.metadata.create_all()은 테이블을 처음 생성할 때만 실행되므로
# 이미 존재하는 테이블에 컬럼을 추가하려면 직접 ALTER TABLE을 실행해야 합니다.
# 이미 존재하는 컬럼이면 except에서 무시합니다(SQLite는 IF NOT EXISTS 미지원).
_MIGRATIONS = [
    "ALTER TABLE wrong_answers ADD COLUMN is_important BOOLEAN DEFAULT FALSE",
    "ALTER TABLE wrong_answers ADD COLUMN options TEXT DEFAULT '[]'",
    "ALTER TABLE wrong_answers ADD COLUMN source_label TEXT DEFAULT ''",
    "ALTER TABLE wrong_answers ADD COLUMN key_summary TEXT DEFAULT ''",
]


def init_db():
    """
    [학습] 앱 시작 시 DB를 초기화합니다.

    1. Base.metadata.create_all() = Base를 상속한 모든 모델 클래스의 테이블을 생성합니다.
       (이미 존재하는 테이블은 건드리지 않습니다)
    2. _MIGRATIONS의 ALTER TABLE SQL을 순서대로 실행합니다.
       각 SQL이 실패해도 (이미 컬럼이 존재하는 경우) 다음 SQL로 계속 진행합니다.
    """
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        for sql in _MIGRATIONS:
            try:
                conn.execute(text(sql))  # text()로 감싸야 SQLAlchemy가 raw SQL로 처리
                conn.commit()
            except Exception:
                pass  # 이미 존재하는 컬럼은 무시 (SQLite의 경우 OperationalError)
