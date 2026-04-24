from fastapi import APIRouter, Header, Query
from fastapi.responses import JSONResponse
from app.services.langgraph_service import LangGraphService
from app.models.schemas import StudyOrganizeRequest
from app.models.database import SessionLocal, StudyMaterial
import uuid
from datetime import datetime

router = APIRouter(prefix="/api/study", tags=["study"])

SUBJECTS = [
    {"id": "audit",       "name": "정보시스템 감리", "icon": "🏛️", "color": "blue"},
    {"id": "biz_plan",    "name": "사업계획",         "icon": "📊", "color": "teal"},
    {"id": "system_arch", "name": "시스템구조",        "icon": "🖥️", "color": "orange"},
    {"id": "sw_eng",      "name": "소프트웨어 공학",  "icon": "⚙️", "color": "green"},
    {"id": "security",    "name": "보안",              "icon": "🔒", "color": "red"},
    {"id": "db",          "name": "데이터베이스",      "icon": "🗄️", "color": "purple"},
]

CHAPTERS = {
    "audit": [
        "감리 법제도 구조",
        "감리 법규 (전자정부법 등)",
        "감리 절차",
        "정보화사업 유형별 표준 점검항목",
        "정보시스템 감리원 윤리 가이드",
        "정보시스템 감리 발주/관리 가이드",
        "정보시스템 운영 및 유지보수 감리 점검가이드",
        "행정기관 및 공공기관 정보시스템 구축운영 지침",
        "소프트웨어사업 계약 및 관리감독에 관한 지침",
        "공공기관의 데이터베이스 표준화 지침",
        "공공데이터 관리지침",
        "공공데이터 제공/관리 실무 매뉴얼",
        "전자정부 성과관리 지침",
        "용역계약일반조건 (계약예규)",
        "협상에 의한 계약체결 기준 (계약예규)",
        "전자정부 웹사이트 품질관리 지침",
        "모바일 전자정부 서비스 관리 지침",
        "모바일 애플리케이션 콘텐츠 접근성 지침 2.0",
        "한국형 웹 콘텐츠 접근성 지침 2.1",
        "CBD SW개발 표준 산출물 관리 가이드",
        "소프트웨어 진흥법",
        "SW 사업대가 산정 가이드",
        "IT 거버넌스 및 감리 종합",
        "정보보안 감리 점검",
        "클라우드 시스템 감리",
        "빅데이터/AI 시스템 감리",
        "개인정보보호 감리",
        "ERP/SI 시스템 감리",
        "국제 감리 표준 비교 (ISACA, ISO)",
        "최신 감리 트렌드 및 신기술 감리",
    ],
    "biz_plan": [
        "프로젝트관리 기본개념 (프로젝트/SW 생애주기, PMBOK)",
        "프로젝트 통합관리",
        "범위관리 (WBS, 요구사항관리, 범위기준선)",
        "시간관리 (일정관리 기법, CPM/PERT, 일정 통제)",
        "원가관리 (기성고/획득가치 EVM)",
        "형상관리 및 버전관리",
        "품질관리 (품질표준, 품질비용, QA/QC)",
        "자원관리 (조직구성, 동기부여)",
        "의사소통관리",
        "리스크관리 (위험 식별/분석/대응)",
        "조달관리 (계약유형, 조달절차)",
        "이해관계자관리",
        "경영이론",
    ],
    "system_arch": [
        "데이터의 표현방식과 처리방식",
        "신호 및 디지털/아날로그 전송",
        "변조 및 다중화 기술",
        "데이터링크층 (Ethernet, VLAN, 교환기술)",
        "VPN 및 광대역 통신 기술 (MPLS, ATM, SONET)",
        "네트워크층 프로토콜 (라우팅 알고리즘)",
        "IP 주소관리 (IPv4, ARP/RARP, ICMP)",
        "IPv6 기술",
        "전송 프로토콜 (TCP, UDP)",
        "QoS 및 소켓 통신",
        "응용층 프로토콜 (DNS, HTTP, 메일)",
        "WPAN 기술 (Bluetooth, ZigBee, UWB)",
        "WBAN 및 이동통신 기술 (LTE, 5G)",
        "인터넷 응용 서비스 (USN, RFID, VoIP)",
        "CDN, ADN 및 클라우드 서비스",
        "인터넷 서비스 구성 기술",
        "시스템구조 이해 (전산기 구조, 기기 구성)",
        "가상화 기술 (하이퍼바이저, VM)",
        "SDN (소프트웨어 정의 네트워킹)",
        "컨테이너화 기술 (Docker, Kubernetes)",
        "MSA (마이크로서비스 아키텍처)",
        "서버리스 및 클라우드 네이티브",
        "사물인터넷(IoT) 기술",
        "EA (Enterprise Architecture)",
        "ITSM/ITIL 및 SLA/SLM",
        "PUE 및 데이터센터 효율화",
        "서버 아키텍처 및 고가용성 (HA)",
        "CPU 및 메모리 구조 (ROM/RAM, GPU)",
        "I/O 시스템 및 분산처리",
        "AR/VR 및 AI 기술 동향",
    ],
    "sw_eng": [
        "SW 공학 개요 및 발전사",
        "SW 개발 프로세스 기본 개념",
        "SW 생명주기 모델 (폭포수, 나선형, 애자일)",
        "CBD 방법론",
        "요구공학 (요구사항 수집 및 분석)",
        "SW 설계 원칙 (응집도, 결합도, SOLID)",
        "객체지향 분석/설계 (OOA/OOD)",
        "디자인 패턴 (GoF 패턴)",
        "SW 아키텍처 패턴 (MSA, SOA, EAI)",
        "UML 다이어그램",
        "SysML 및 feature diagram",
        "OCL (Object Constraint Language) 및 형식 명세",
        "SW 품질 표준 (ISO/IEC 9126, 25010)",
        "ISO/IEC 14598, 12119, 25000 (SQuARE)",
        "GS 인증 및 ISO/IEC 5055",
        "SW 프로세스 표준 (ISO/IEC 12207)",
        "CMM 및 CMMI V1.3",
        "CMMI V2.0",
        "SPICE (ISO/IEC 15504)",
        "SW 검증과 확인 (V&V)",
        "SW 테스트 기법 (블랙박스/화이트박스)",
        "SW 비용 산정 기초 (LOC, Delphi)",
        "COCOMO 모델",
        "기능점수 (Function Point)",
        "Refactoring 및 재공학",
        "CASE 도구 및 AOP",
        "프레임워크 (Framework)",
        "DevOps 및 CI/CD",
        "SW 변경관리 및 형상관리",
        "SW 보안 개발 (SDL) 및 MISRA-C",
    ],
    "security": [
        "보안 목표 및 CIA 3요소",
        "암호화 기본 원리",
        "대칭키 암호화 (DES, AES, SEED 등)",
        "비대칭키 암호화 (RSA, ECC 등)",
        "해시 함수 (SHA, MD5)",
        "전자서명",
        "PKI (Public Key Infrastructure)",
        "TCP/IP 보안 및 SSL/TLS",
        "SET (전자상거래 보안)",
        "IPsec",
        "Kerberos",
        "SSO/EAM/IAM",
        "VPN (Virtual Private Network)",
        "무선 네트워크 보안",
        "방화벽 (Firewall)",
        "IDS (침입 탐지 시스템)",
        "IPS (침입 방지 시스템)",
        "ESM/UTM/NAC",
        "AAA 및 접근통제 (DAC/MAC/RBAC)",
        "블록체인 보안",
        "해킹 및 공격 기법 분류",
        "DOS/DDOS 공격",
        "APT (지능형 지속 위협)",
        "디지털 포렌식",
        "웹 취약점 (OWASP Top 10)",
        "모바일 및 소프트웨어 공급망 보안",
        "BCP/DRS (업무연속성/재해복구)",
        "ISMS-P (정보보호 관리체계)",
        "ISO 27001 및 Common Criteria",
        "개인정보보호 및 보안 법규",
    ],
    "db": [
        "데이터베이스 시스템 개념 및 이론",
        "데이터 모델 (관계형, 객체지향, 계층형)",
        "데이터베이스 설계 및 정규화 (1NF~BCNF)",
        "데이터 아키텍처 및 구축 방법론 v4.0",
        "공공기관의 데이터베이스 표준화 지침",
        "관계대수 및 릴레이션",
        "SQL DML (SELECT, INSERT, UPDATE, DELETE)",
        "SQL DDL/DCL/TCL",
        "고급 SQL (JOIN, 서브쿼리, 절차형 SQL)",
        "ODBC/JDBC",
        "DB 성능 (인덱스, 튜닝, 트랜잭션)",
        "동시성 제어 (Locking, MVCC)",
        "DB 백업 및 복구 (데이터 마이그레이션 포함)",
        "저장장치 및 메모리 DB",
        "데이터베이스 보안",
        "웹기반 정보시스템",
        "정보검색 및 검색엔진",
        "분산 DBMS 및 모바일 DB",
        "멀티미디어 DB 및 GIS",
        "Open API 및 공공데이터",
        "빅데이터 기술 (저장, 처리, 분석, 시각화)",
        "NoSQL",
        "데이터마이닝",
        "데이터 웨어하우스 (DW) 및 OLAP",
        "ETL 프로세스",
        "데이터 품질 관리",
        "공공데이터 관리 및 활용",
        "AI학습데이터 구축",
        "데이터 레이크 및 레이크하우스",
        "클라우드 DB 및 데이터 파이프라인",
    ],
}

SUBJECT_NAMES = {s["id"]: s["name"] for s in SUBJECTS}


@router.get("/subjects")
async def get_subjects():
    return SUBJECTS


@router.get("/subjects/{subject_id}/chapters")
async def get_chapters(subject_id: str):
    return [{"id": str(i), "name": ch} for i, ch in enumerate(CHAPTERS.get(subject_id, []))]


@router.post("/organize")
async def organize_content(
    req: StudyOrganizeRequest,
    x_session_token: str = Header(..., alias="X-Session-Token"),
):
    svc = LangGraphService()
    result = await svc.organize_study_material(
        req.subject, req.chapter, req.past_exams, x_session_token
    )
    material_id = f"study_{datetime.now().strftime('%Y%m%d')}_{uuid.uuid4().hex[:6]}"
    confidence = result.get("confidence", {})
    db = SessionLocal()
    try:
        mat = StudyMaterial(
            id=material_id,
            subject=req.subject,
            chapter=req.chapter,
            content={
                "summary": result.get("summary", ""),
                "key_concepts": result.get("key_concepts", []),
                "examples": result.get("examples", []),
                "organized_content": result.get("organized_content", ""),
                "confidence": confidence,
                "evaluation": result.get("evaluation", {}),
                "search_sources": [
                    {"title": r.get("title", ""), "url": r.get("url", "")}
                    for r in result.get("search_results", [])[:5]
                ],
                "pdf_sources": result.get("pdf_sources", []),
            },
        )
        db.add(mat)
        db.commit()
    finally:
        db.close()
    return {"id": material_id, "confidence": confidence, **result}


@router.get("/materials")
async def get_materials(
    subject: str = Query(None),
    bookmarked: bool = Query(False),
):
    db = SessionLocal()
    try:
        q = db.query(StudyMaterial)
        if subject:
            q = q.filter(StudyMaterial.subject == subject)
        if bookmarked:
            q = q.filter(StudyMaterial.bookmarked == True)
        return [
            {
                "id": m.id,
                "subject": m.subject,
                "chapter": m.chapter,
                "bookmarked": m.bookmarked,
                "created_at": m.created_at.isoformat(),
                "summary": (m.content or {}).get("summary", ""),
            }
            for m in q.order_by(StudyMaterial.created_at.desc()).all()
        ]
    finally:
        db.close()


@router.get("/materials/{material_id}")
async def get_material_detail(material_id: str):
    db = SessionLocal()
    try:
        m = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()
        if not m:
            from fastapi import HTTPException
            raise HTTPException(404, "학습자료를 찾을 수 없습니다.")
        return {
            "id": m.id,
            "subject": m.subject,
            "chapter": m.chapter,
            "content": m.content,
            "bookmarked": m.bookmarked,
            "created_at": m.created_at.isoformat(),
        }
    finally:
        db.close()


@router.post("/bookmark/{material_id}")
async def toggle_bookmark(material_id: str):
    db = SessionLocal()
    try:
        m = db.query(StudyMaterial).filter(StudyMaterial.id == material_id).first()
        if not m:
            from fastapi import HTTPException
            raise HTTPException(404, "학습자료를 찾을 수 없습니다.")
        m.bookmarked = not m.bookmarked
        db.commit()
        return {"bookmarked": m.bookmarked}
    finally:
        db.close()


@router.get("/search")
async def search_materials(q: str = Query(...), subject: str = Query(None)):
    db = SessionLocal()
    try:
        query = db.query(StudyMaterial)
        if subject:
            query = query.filter(StudyMaterial.subject == subject)
        results = [
            {"id": m.id, "subject": m.subject, "chapter": m.chapter,
             "summary": (m.content or {}).get("summary", "")}
            for m in query.all()
            if q.lower() in str(m.content).lower()
        ]
        return results
    finally:
        db.close()
