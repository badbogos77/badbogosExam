"""
[학습] app/core/langgraph/nodes/summarizer.py — Study Organizer의 정리·요약 노드

Study Organizer 워크플로우에서 학습자료를 단계별로 처리하는 3개 노드입니다.

노드 실행 순서 (study_organizer.py에 정의된 그래프):
  pdf_retrieve → extract_key_concepts → organize_by_topic → evaluate → create_summary → add_examples

각 노드는 이전 노드의 결과(state)를 받아 처리 후 업데이트된 state를 반환합니다.
프롬프트는 study_prompts.py에 정의된 상수를 사용합니다 (관심사 분리).
"""

from app.services.llm_service import LLMService
from app.core.prompts.study_prompts import (
    CONCEPT_EXTRACTION_PROMPT,
    ORGANIZE_PROMPT,
    SUMMARY_PROMPT,
    EXAMPLES_PROMPT,
)
from langchain_core.messages import HumanMessage

_svc = LLMService()


async def extract_key_concepts(state: dict) -> dict:
    """
    [학습] 노드: 기출 PDF 텍스트에서 핵심 개념을 추출합니다.

    raw_content (리스트)를 "\n"으로 연결해 하나의 텍스트로 만들어 LLM에게 전달합니다.
    LLM은 "- 개념명" 형식으로 응답합니다.

    파싱 로직:
      - 응답을 줄 단위로 분리 (split("\n"))
      - "- "로 시작하는 줄만 선택 (startswith("-"))
      - "- " 접두사를 제거 (lstrip("- ").strip())
      - 하나도 추출하지 못하면 기본값 반환

    tags=["study", "extract_concepts"] → LangSmith에서 단계를 구분합니다.
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="개념 추출",
        tags=["study", "extract_concepts"],
    )
    content = "\n".join(state["raw_content"])
    prompt = CONCEPT_EXTRACTION_PROMPT.format(
        subject=state["subject"], chapter=state["chapter"], content=content
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    # [학습] 응답에서 "- 개념명" 형식의 줄만 추출
    concepts = [
        line.strip().lstrip("- ").strip()
        for line in response.content.split("\n")
        if line.strip().startswith("-")
    ]
    return {**state, "key_concepts": concepts or ["핵심 개념 1", "핵심 개념 2"]}


async def organize_by_topic(state: dict) -> dict:
    """
    [학습] 노드: 핵심 개념을 주제별로 체계적으로 정리합니다.

    pdf_sources에서 기출 연도 레이블을 추출해 프롬프트에 포함합니다.
    (예: "2024년 제25회, 2023년 제24회, ...")
    LLM은 상세한 마크다운 학습 자료를 생성합니다.

    ORGANIZE_PROMPT는 개요, 핵심 개념 상세, 출제 경향, 암기표 등을 포함한
    구조화된 형식을 요구합니다 (study_prompts.py 참조).
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="내용 정리",
        tags=["study", "organize"],
    )
    pdf_sources = state.get("pdf_sources", [])
    # PDF 출처 레이블 목록 생성 (예: "2024년 제25회, 2023년 제24회")
    pdf_sources_text = (
        ", ".join(s["label"] for s in pdf_sources) if pdf_sources else "기출문제"
    )
    prompt = ORGANIZE_PROMPT.format(
        subject=state["subject"],
        chapter=state["chapter"],
        concepts="\n".join(state["key_concepts"]),  # 개념 목록을 줄바꿈으로 연결
        content="\n".join(state["raw_content"]),
        pdf_sources_text=pdf_sources_text,
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "organized_content": response.content}


async def create_summary(state: dict) -> dict:
    """
    [학습] 노드: 정리된 내용에서 400자 이내 핵심 요약을 생성합니다.

    organize_by_topic에서 만든 organized_content를 바탕으로 요약합니다.
    시험 직전에 빠르게 복습할 수 있는 핵심 요약문을 목표로 합니다.
    """
    llm = _svc.get_llm(
        state["session_token"],
        run_name="요약 생성",
        tags=["study", "summary"],
    )
    prompt = SUMMARY_PROMPT.format(
        subject=state["subject"],
        chapter=state["chapter"],
        organized_content=state["organized_content"],
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "summary": response.content}
