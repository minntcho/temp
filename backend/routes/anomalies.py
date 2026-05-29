from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from database.models import User
from routes.auth import TierChecker
from services.anomaly_artifact_service import AnomalyArtifactService

router = APIRouter(prefix="/api/anomalies", tags=["Anomalies"])


def get_anomaly_artifact_service() -> AnomalyArtifactService:
    return AnomalyArtifactService.from_environment()


@router.get("/candidates")
def list_anomaly_candidates(
    service: AnomalyArtifactService = Depends(get_anomaly_artifact_service),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return {"items": service.list_candidates()}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/candidates/{candidate_id}")
def get_anomaly_candidate(
    candidate_id: str,
    service: AnomalyArtifactService = Depends(get_anomaly_artifact_service),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return service.get_candidate(candidate_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/candidates/{candidate_id}/evidence")
def get_anomaly_candidate_evidence(
    candidate_id: str,
    service: AnomalyArtifactService = Depends(get_anomaly_artifact_service),
    current_user: User = Depends(TierChecker(allowed_tiers=[0])),
):
    try:
        return service.get_candidate_evidence(candidate_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
