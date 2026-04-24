"""
[학습] app/services/langgraph_service.py — LangGraph 워크플로우 통합 서비스

4개의 LangGraph 워크플로우를 관리하는 파사드(Facade) 서비스입니다.
라우터에서 직접 그래프를 다루지 않고 이 서비스를 통해 호출합니다.

패턴: 지연 초기화(Lazy Initialization)
  - 앱 시작 시 그래프를 즉시 생성하지 않고 첫 호출 시 생성합니다.
  - @property + None 체크 패턴으로 구현합니다.
  - 이유: 그래프 생성에 시간이 걸리고, 사용하지 않는 그래프는 생성할 필요가 없습니다.

4개 LangGraph 워크플로우:
  1. study_graph    → Study Organizer (학습자료 정리)
  2. qa_graph       → QA Agent (질문 답변)
  3. quiz_graph     → Quiz Generator (퀴즈 생성)
  4. analysis_graph → Analysis Agent (오답 분석)
"""

from app.core.langgraph.workflows.study_organizer import create_study_organizer_graph
from app.core.langgraph.workflows.qa_agent import create_qa_agent
from app.core.langgraph.workflows.quiz_generator import create_quiz_generator
from app.core.langgraph.workflows.analysis_agent import create_analysis_agent
from typing import List, Optional
import uuid


class LangGraphService:
    def __init__(self):
        # [학습] None으로 초기화 — 첫 .property 접근 시 그래프가 생성됩니다
        self._study_graph   = None
        self._qa_graph      = None
        self._quiz_graph    = None
        self._analysis_graph = None

    @property
    def study_graph(self):
        """지연 초기화: 처음 접근할 때만 그래프를 생성합니다."""
        if not self._study_graph:
            self._study_graph = create_study_organizer_graph()
        return self._study_graph

    @property
    def qa_graph(self):
        if not self._qa_graph:
            self._qa_graph = create_qa_agent()
        return self._qa_graph

    @property
    def quiz_graph(self):
        if not self._quiz_graph:
            self._quiz_graph = create_quiz_generator()
        return self._quiz_graph

    @property
    def analysis_graph(self):
        if not self._analysis_graph:
            self._analysis_graph = create_analysis_agent()
        return self._analysis_graph

    async def organize_study_material(
        self, subject: str, chapter: str, past_exams: List[dict], session_token: str
    ) -> dict:
        """
        [학습] Study Organizer 그래프를 실행합니다.

        ainvoke() = 비동기로 그래프 전체를 실행하고 최종 상태(state)를 반환합니다.
        초기 state 딕셔너리에 모든 필드를 빈 값으로 초기화해야 합니다.
        (TypedDict로 정의된 StudyOrganizerState의 모든 키를 채워야 합니다)
        """
        return await self.study_graph.ainvoke({
            "subject": subject,
            "chapter": chapter,
            "raw_content": [str(e) for e in past_exams],  # 과거 기출 자료
            "search_results": [],
            "pdf_sources": [],
            "confidence": {},
            "evaluation": {},
            "organized_content": "",
            "key_concepts": [],
            "examples": [],
            "summary": "",
            "session_token": session_token,
        })

    async def generate_quiz(
        self,
        subject: str,
        chapter: Optional[str],
        num_questions: int,
        difficulty: str,
        session_token: str,
    ) -> dict:
        """
        [학습] Quiz Generator 그래프를 실행하고 퀴즈 ID를 부여합니다.

        그래프 결과의 generated_questions를 꺼내 새 UUID와 time_limit을 계산합니다.
        time_limit = 문제 수 × 90초 (문제당 1분 30초)
        """
        result = await self.quiz_graph.ainvoke({
            "subject": subject,
            "chapter": chapter or "",
            "difficulty": difficulty,
            "num_questions": num_questions,
            "base_questions": [],
            "generated_questions": [],
            "pdf_context": "",
            "pdf_sources": [],
            "session_token": session_token,
        })
        return {
            "id": str(uuid.uuid4()),                          # 퀴즈 세션 UUID
            "questions": result.get("generated_questions", []),
            "time_limit": num_questions * 90,                 # 초 단위 제한 시간
        }

    async def answer_question(self, question: str, session_token: str) -> dict:
        """
        [학습] QA Agent 그래프를 실행합니다.

        QAState의 모든 필드를 빈 값으로 초기화합니다.
        그래프가 완료되면 answer, sources, confidence, evaluation이 채워집니다.
        """
        return await self.qa_graph.ainvoke({
            "question": question,
            "context": [],
            "search_results": [],
            "confidence": {},
            "evaluation": {},
            "thinking": "",
            "answer": "",
            "sources": [],
            "session_token": session_token,
        })

    async def analyze_wrong_answers(
        self, wrong_answers: List[dict], session_token: str
    ) -> dict:
        """Analysis Agent 그래프를 실행해 오답 패턴 분석 결과를 반환합니다."""
        return await self.analysis_graph.ainvoke({
            "wrong_answers": wrong_answers,
            "patterns": [],
            "weak_topics": [],
            "study_plan": "",
            "session_token": session_token,
        })
