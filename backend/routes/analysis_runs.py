from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from database.models import User
from routes.auth import TierChecker
from services.analysis_artifact_service import AnalysisArtifactService

router = APIRouter(prefix="/api/analysis-runs", tags=["Analysis Runs"])


def get_analysis_artifact_service() -> AnalysisArtifactService:
    return AnalysisArtifactService.from_environment()


@router.get("")
def list_analysis_runs(
    service: AnalysisArtifactService = Depends(get_analysis_artifact_service),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return {"items": service.list_runs()}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{analysis_run_id}/initial-results")
def list_initial_analysis_results(
    analysis_run_id: str,
    service: AnalysisArtifactService = Depends(get_analysis_artifact_service),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return {"items": service.list_initial_results(analysis_run_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{analysis_run_id}/review-queue")
def list_review_queue_items(
    analysis_run_id: str,
    service: AnalysisArtifactService = Depends(get_analysis_artifact_service),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return {"items": service.list_review_queue_items(analysis_run_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
