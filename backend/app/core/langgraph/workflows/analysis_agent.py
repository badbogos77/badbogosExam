"""
[학습] app/core/langgraph/workflows/analysis_agent.py — Analysis Agent 워크플로우

오답 데이터를 분석해 패턴·취약 주제·학습 계획을 생성하는 LangGraph 워크플로우입니다.

워크플로우 흐름도 (모두 고정 엣지):
  analyze_patterns → identify_weak_topics → create_study_plan → END

각 단계 역할:
  1. analyze_patterns    : 오답을 4가지 관점으로 분석 (과목별/유형별/키워드/원인)
  2. identify_weak_topics: 분석 결과에서 취약 주제를 우선순위순으로 추출
  3. create_study_plan   : 취약 주제 기반 5일 집중 학습 계획 생성

컨텍스트 절약 전략 (_summarize_wrong_answers):
  오답이 많으면 LLM 컨텍스트(토큰)를 초과할 수 있습니다.
  과목별로 그룹화하고 과목당 최대 15개만 표시합니다.
  (이전에는 전체 20개 제한이었으나, 과목별 15개로 변경해 다양성을 확보)
"""

from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from app.services.llm_service import LLMService
from app.core.prompts.analysis_prompts import (
    PATTERN_PROMPT,
    WEAK_TOPICS_PROMPT,
    STUDY_PLAN_PROMPT,
)
from app.core.subjects import subject_name
from app.models.llm_schemas import WeakTopicList
from app.services.structured_output import LLMOutputError, invoke_structured
from langchain_core.messages import HumanMessage
from collections import Counter

_svc = LLMService()


class AnalysisState(TypedDict):
    """
    [학습] Analysis Agent의 상태(State) 타입 정의

    wrong_answers: 분석할 오답 딕셔너리 목록 (quiz.py 또는 notes.py에서 전달)
    patterns     : 오답 패턴 분석 결과 (analyze_patterns에서 채워짐)
    weak_topics  : 취약 주제 목록 (identify_weak_topics에서 채워짐)
    study_plan   : 5일 학습 계획 마크다운 (create_study_plan에서 채워짐)
    """
    wrong_answers: List[dict]
    patterns: List[str]
    weak_topics: List[str]
    study_plan: str


def _summarize_wrong_answers(wrong_answers: List[dict]) -> str:
    """
    [학습] 오답 목록을 LLM 컨텍스트 효율적인 텍스트로 변환합니다.

    전략:
      1. dict.setdefault(key, []) → key가 없으면 빈 리스트 생성 후 반환
      2. 과목별로 그룹화 (예: {"audit": [...], "db": [...], ...})
      3. 각 과목당 최대 15개만 포함 (토큰 절약)
      4. 초과분은 "... 외 N개" 로 요약

    출력 예시:
      [audit] (12개 오답)
        - [감리 절차] 정보시스템 감리 절차에서 착수회의 시기는? (2024년 제25회)
        - [감리 법규] 전자정부법 제58조에 따른 감리 대상은?
      [db] (8개 오답)
        - [SQL] ...
    """
    subject_groups: dict = {}
    for w in wrong_answers:
        subj = w.get("subject", "미분류")
        subject_groups.setdefault(subj, []).append(w)

    lines = []
    for subj, items in subject_groups.items():
        lines.append(f"\n[{subject_name(subj)}] ({len(items)}개 오답)")
        for w in items[:15]:   # 과목당 최대 15개
            q_text = (w.get("question") or "")[:60]   # 문제를 60자로 자름
            chapter = w.get("chapter", "")
            source = w.get("source_label", "")
            lines.append(f"  - [{chapter}] {q_text}" + (f" ({source})" if source else ""))
        if len(items) > 15:
            lines.append(f"  ... 외 {len(items) - 15}개")   # 초과분 요약

    return "\n".join(lines)


async def analyze_patterns(state: dict) -> dict:
    """
    [학습] 노드 1: 오답을 4가지 관점으로 분석합니다.

    PATTERN_PROMPT는 다음을 요청합니다:
      1. 과목별 취약점 (어느 과목에 오답이 집중되는지)
      2. 문제 유형별 취약점 (정의형/절차형/비교형/계산형/사례형)
      3. 반복 오답 키워드 (자주 틀리는 개념/용어)
      4. 오답 원인 유형화 (개념 혼동/암기 부족/계산 실수)

    LLM 응답을 줄 단위로 분리해 각 줄을 패턴 항목으로 저장합니다.
    빈 줄은 필터링합니다.
    """
    llm = _svc.get_llm(temperature=0)
    wrong_answers = state["wrong_answers"]
    if not wrong_answers:
        return {**state, "patterns": ["오답 데이터가 없습니다."]}

    wa_text = _summarize_wrong_answers(wrong_answers)
    prompt = PATTERN_PROMPT.format(wrong_answers=wa_text, total=len(wrong_answers))
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    patterns = [line.strip() for line in response.content.split("\n") if line.strip()]
    return {**state, "patterns": patterns}


async def identify_weak_topics(state: dict) -> dict:
    """
    [학습] 노드 2: 분석 패턴에서 취약 주제를 추출합니다.

    응답은 WeakTopicList 스키마(JSON)로 받으며, 각 항목은 "[과목명] 주제명 — 이유" 형식입니다.
    우선순위 순서로 최대 10개이며, 하나도 얻지 못하면 오류를 냅니다.
    (빈 목록으로 학습 계획을 만들면 오답과 무관한 내용이 생성됩니다)
    """
    llm = _svc.get_llm(temperature=0, schema=WeakTopicList)
    prompt = WEAK_TOPICS_PROMPT.format(patterns="\n".join(state["patterns"]))
    result = await invoke_structured(llm, WeakTopicList, prompt)
    topics = [t.strip() for t in result.weak_topics if t.strip()]
    if not topics:
        raise LLMOutputError("취약 주제를 추출하지 못했습니다.")
    return {**state, "weak_topics": topics}


async def create_study_plan(state: dict) -> dict:
    """
    [학습] 노드 3: 취약 주제 기반 5일 학습 계획을 생성합니다.

    STUDY_PLAN_PROMPT는 아래 형식의 학습 계획을 요청합니다:
      Day 1: [주제], [학습 방법], [예상 시간]
      Day 2: ...
      ...
      Day 5: 전체 약점 복습 + 모의 퀴즈

    결과는 state["study_plan"]에 마크다운 문자열로 저장됩니다.
    """
    llm = _svc.get_llm(temperature=0)
    prompt = STUDY_PLAN_PROMPT.format(weak_topics="\n".join(state["weak_topics"]))
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "study_plan": response.content}


def create_analysis_agent():
    """
    [학습] Analysis Agent 그래프를 생성하고 컴파일합니다.

    3개 노드가 순서대로 실행됩니다 (분기 없음):
      analyze_patterns → identify_weak_topics → create_study_plan → END

    각 노드의 LLM 호출은 이전 노드의 결과를 입력으로 사용합니다:
      wrong_answers → patterns → weak_topics → study_plan
    """
    wf = StateGraph(AnalysisState)

    wf.add_node("analyze_patterns",     analyze_patterns)
    wf.add_node("identify_weak_topics", identify_weak_topics)
    wf.add_node("create_study_plan",    create_study_plan)

    wf.set_entry_point("analyze_patterns")

    wf.add_edge("analyze_patterns",     "identify_weak_topics")
    wf.add_edge("identify_weak_topics", "create_study_plan")
    wf.add_edge("create_study_plan",    END)

    return wf.compile()
