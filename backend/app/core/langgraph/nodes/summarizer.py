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
    concepts = [
        line.strip().lstrip("- ").strip()
        for line in response.content.split("\n")
        if line.strip().startswith("-")
    ]
    return {**state, "key_concepts": concepts or ["핵심 개념 1", "핵심 개념 2"]}


async def organize_by_topic(state: dict) -> dict:
    llm = _svc.get_llm(
        state["session_token"],
        run_name="내용 정리",
        tags=["study", "organize"],
    )
    pdf_sources = state.get("pdf_sources", [])
    pdf_sources_text = (
        ", ".join(s["label"] for s in pdf_sources) if pdf_sources else "기출문제"
    )
    prompt = ORGANIZE_PROMPT.format(
        subject=state["subject"],
        chapter=state["chapter"],
        concepts="\n".join(state["key_concepts"]),
        content="\n".join(state["raw_content"]),
        pdf_sources_text=pdf_sources_text,
    )
    response = await llm.ainvoke([HumanMessage(content=prompt)])
    return {**state, "organized_content": response.content}


async def create_summary(state: dict) -> dict:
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
