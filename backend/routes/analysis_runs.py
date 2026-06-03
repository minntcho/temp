from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Protocol

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database.connection import SessionLocal
from database.models import User
from security.authz import Action, require_action
from services.analysis_artifact_service import AnalysisArtifactService
from services.analysis_db_service import AnalysisDbReadService
from services.analysis_review_command_service import (
    AnalysisReviewCommandService,
    AppliedResultCommand,
    InvalidAnalysisReviewTransition,
    ResolveReviewItemCommand,
    ReviewEventCommand,
)

router = APIRouter(prefix="/api/analysis-runs", tags=["Analysis Runs"])
replay_router = APIRouter(prefix="/api/replay/analysis-runs", tags=["Analysis Replay"])

ANALYSIS_ACCESS_MODE_ENV = "ANALYSIS_ACCESS_MODE"
ANALYSIS_READ_SOURCE_ENV = "ANALYSIS_READ_SOURCE"
ANALYSIS_DB_BUNDLE_ID_ENV = "ANALYSIS_DB_BUNDLE_ID"
ANALYSIS_ARTIFACT_WRITE_MODE_ENV = "ANALYSIS_ARTIFACT_WRITE_MODE"


class AnalysisService(Protocol):
    def list_runs(self) -> list[dict[str, str]]: ...

    def list_initial_results(self, analysis_run_id: str) -> list[dict[str, str]]: ...

    def list_review_queue_items(self, analysis_run_id: str) -> list[dict[str, str]]: ...

    def list_review_events(self, analysis_run_id: str, queue_item_id: str) -> list[dict[str, str]]: ...

    def get_review_queue_comparison(self, analysis_run_id: str, queue_item_id: str) -> dict[str, str]: ...


class AnalysisArtifactWriteService(Protocol):
    def append_review_event(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        event: dict[str, str],
    ) -> dict[str, str]: ...

    def append_applied_result(
        self,
        analysis_run_id: str,
        queue_item_id: str,
        result: dict[str, str],
    ) -> dict[str, str]: ...


def get_analysis_artifact_service() -> AnalysisArtifactService:
    return AnalysisArtifactService.from_environment()


def open_analysis_db_session() -> Session:
    return SessionLocal()


def get_analysis_source() -> str:
    read_source = os.getenv(ANALYSIS_READ_SOURCE_ENV, "db").strip().lower()
    access_mode = os.getenv(ANALYSIS_ACCESS_MODE_ENV, "runtime").strip().lower()
    if access_mode == "runtime" and read_source in {"artifact", "artifacts"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Runtime analysis access mode requires ANALYSIS_READ_SOURCE=db",
        )
    return read_source


def require_analysis_artifact_write_mode() -> None:
    write_mode = os.getenv(ANALYSIS_ARTIFACT_WRITE_MODE_ENV, "").strip().lower()
    if write_mode not in {"replay", "test"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Artifact-backed analysis writes require explicit replay/test mode",
        )


def get_analysis_read_service() -> Iterator[AnalysisService]:
    read_source = get_analysis_source()
    if read_source in {"artifact", "artifacts"}:
        yield get_analysis_artifact_service()
        return
    if read_source == "db":
        db = open_analysis_db_session()
        try:
            yield AnalysisDbReadService(db, bundle_id=os.getenv(ANALYSIS_DB_BUNDLE_ID_ENV))
        finally:
            db.close()
        return
    raise ValueError(f"unsupported analysis read source: {read_source}")


def get_analysis_write_service() -> Iterator[AnalysisArtifactWriteService | AnalysisReviewCommandService]:
    read_source = get_analysis_source()
    if read_source in {"artifact", "artifacts"}:
        require_analysis_artifact_write_mode()
        yield get_analysis_artifact_service()
        return
    if read_source == "db":
        db = open_analysis_db_session()
        try:
            yield AnalysisReviewCommandService(db, bundle_id=os.getenv(ANALYSIS_DB_BUNDLE_ID_ENV))
        finally:
            db.close()
        return
    raise ValueError(f"unsupported analysis write source: {read_source}")


def get_analysis_replay_read_service(
    service: AnalysisArtifactService = Depends(get_analysis_artifact_service),
) -> AnalysisService:
    return service


def get_analysis_replay_write_service(
    service: AnalysisArtifactService = Depends(get_analysis_artifact_service),
) -> AnalysisArtifactWriteService:
    require_analysis_artifact_write_mode()
    return service


@router.get("")
def list_analysis_runs(
    service: AnalysisService = Depends(get_analysis_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_RUN_LIST)),
):
    try:
        return {"items": service.list_runs()}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{analysis_run_id}/initial-results")
def list_initial_analysis_results(
    analysis_run_id: str,
    service: AnalysisService = Depends(get_analysis_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_RUN_INITIAL_RESULTS_READ)),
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
    service: AnalysisService = Depends(get_analysis_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_QUEUE_READ)),
):
    try:
        return {"items": service.list_review_queue_items(analysis_run_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{analysis_run_id}/review-queue/{queue_item_id}/review-events")
def list_review_events(
    analysis_run_id: str,
    queue_item_id: str,
    service: AnalysisService = Depends(get_analysis_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_EVENTS_READ)),
):
    try:
        return {"items": service.list_review_events(analysis_run_id, queue_item_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/{analysis_run_id}/review-queue/{queue_item_id}/review-events",
    status_code=status.HTTP_201_CREATED,
)
def append_review_event(
    analysis_run_id: str,
    queue_item_id: str,
    payload: ReviewEventCommand,
    service: AnalysisArtifactWriteService | AnalysisReviewCommandService = Depends(get_analysis_write_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_APPEND_EVENT)),
):
    try:
        if isinstance(service, AnalysisReviewCommandService):
            event = payload.model_copy(update={"reviewer_id": current_user.email})
            return service.append_review_event(
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
                event=event,
            )
        return service.append_review_event(
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            event=payload.model_dump(),
        )
    except InvalidAnalysisReviewTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/{analysis_run_id}/review-queue/{queue_item_id}/apply",
    status_code=status.HTTP_201_CREATED,
)
def append_applied_result(
    analysis_run_id: str,
    queue_item_id: str,
    payload: AppliedResultCommand,
    service: AnalysisArtifactWriteService | AnalysisReviewCommandService = Depends(get_analysis_write_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_APPLY)),
):
    try:
        if isinstance(service, AnalysisReviewCommandService):
            result = payload.model_copy(update={"applied_by": current_user.email})
            return service.append_applied_result(
                analysis_run_id=analysis_run_id,
                queue_item_id=queue_item_id,
                result=result,
            )
        return service.append_applied_result(
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            result=payload.model_dump(),
        )
    except InvalidAnalysisReviewTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post(
    "/{analysis_run_id}/review-queue/{queue_item_id}/resolve",
    status_code=status.HTTP_201_CREATED,
)
def resolve_review_item(
    analysis_run_id: str,
    queue_item_id: str,
    payload: ResolveReviewItemCommand,
    service: AnalysisArtifactWriteService | AnalysisReviewCommandService = Depends(get_analysis_write_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_RESOLVE)),
):
    if not isinstance(service, AnalysisReviewCommandService):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Review resolution command requires DB-backed analysis source",
        )
    try:
        applied_result = (
            payload.applied_result.model_copy(update={"applied_by": current_user.email})
            if payload.applied_result is not None
            else None
        )
        command = payload.model_copy(
            update={
                "reviewer_id": current_user.email,
                "applied_result": applied_result,
            }
        )
        return service.resolve_review_item(
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            command=command,
        )
    except InvalidAnalysisReviewTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{analysis_run_id}/review-queue/{queue_item_id}/comparison")
def get_review_queue_comparison(
    analysis_run_id: str,
    queue_item_id: str,
    service: AnalysisService = Depends(get_analysis_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_COMPARISON_READ)),
):
    try:
        return service.get_review_queue_comparison(analysis_run_id, queue_item_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.get("")
def list_replay_analysis_runs(
    service: AnalysisService = Depends(get_analysis_replay_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_RUN_LIST)),
):
    try:
        return {"items": service.list_runs()}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.get("/{analysis_run_id}/initial-results")
def list_replay_initial_analysis_results(
    analysis_run_id: str,
    service: AnalysisService = Depends(get_analysis_replay_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_RUN_INITIAL_RESULTS_READ)),
):
    try:
        return {"items": service.list_initial_results(analysis_run_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.get("/{analysis_run_id}/review-queue")
def list_replay_review_queue_items(
    analysis_run_id: str,
    service: AnalysisService = Depends(get_analysis_replay_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_QUEUE_READ)),
):
    try:
        return {"items": service.list_review_queue_items(analysis_run_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.get("/{analysis_run_id}/review-queue/{queue_item_id}/review-events")
def list_replay_review_events(
    analysis_run_id: str,
    queue_item_id: str,
    service: AnalysisService = Depends(get_analysis_replay_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_EVENTS_READ)),
):
    try:
        return {"items": service.list_review_events(analysis_run_id, queue_item_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.post(
    "/{analysis_run_id}/review-queue/{queue_item_id}/review-events",
    status_code=status.HTTP_201_CREATED,
)
def append_replay_review_event(
    analysis_run_id: str,
    queue_item_id: str,
    payload: ReviewEventCommand,
    service: AnalysisArtifactWriteService = Depends(get_analysis_replay_write_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_APPEND_EVENT)),
):
    try:
        return service.append_review_event(
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            event=payload.model_dump(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.post(
    "/{analysis_run_id}/review-queue/{queue_item_id}/apply",
    status_code=status.HTTP_201_CREATED,
)
def append_replay_applied_result(
    analysis_run_id: str,
    queue_item_id: str,
    payload: AppliedResultCommand,
    service: AnalysisArtifactWriteService = Depends(get_analysis_replay_write_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_APPLY)),
):
    try:
        return service.append_applied_result(
            analysis_run_id=analysis_run_id,
            queue_item_id=queue_item_id,
            result=payload.model_dump(),
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@replay_router.get("/{analysis_run_id}/review-queue/{queue_item_id}/comparison")
def get_replay_review_queue_comparison(
    analysis_run_id: str,
    queue_item_id: str,
    service: AnalysisService = Depends(get_analysis_replay_read_service),
    current_user: User = Depends(require_action(Action.ANALYSIS_REVIEW_COMPARISON_READ)),
):
    try:
        return service.get_review_queue_comparison(analysis_run_id, queue_item_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
