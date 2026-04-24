"""
[학습] app/api/routes/dashboard.py — 대시보드 통계 엔드포인트

StatsService를 통해 DB에서 통계를 조회합니다.
단순한 위임(delegation) 패턴: 라우터는 HTTP 처리만, 실제 로직은 서비스에 위임합니다.

엔드포인트:
  GET /api/dashboard/stats    → 총 학습시간, 퀴즈 횟수, 정답률, 취약 과목
  GET /api/dashboard/progress → 과목별 평균 점수 (진행도)
"""

from fastapi import APIRouter
from app.services.stats_service import StatsService

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
async def get_stats():
    """
    [학습] 대시보드 상단 통계를 반환합니다.

    StatsService().get_stats()는 SQLAlchemy 집계 쿼리를 실행합니다:
      - 총 응시 횟수 (COUNT)
      - 평균 정답률 (AVG)
      - 총 학습 시간 (SUM)
      - 취약 과목 상위 3개 (GROUP BY + ORDER BY + LIMIT)
    """
    svc = StatsService()
    return svc.get_stats()


@router.get("/progress")
async def get_progress():
    """
    [학습] 과목별 평균 점수를 반환합니다.

    6개 과목별로 AVG(score) 쿼리를 실행합니다.
    프론트엔드에서 레이더 차트(거미줄 그래프)로 시각화합니다.
    응시 기록이 없는 과목은 0.0으로 반환됩니다.
    """
    svc = StatsService()
    return svc.get_progress()
