from __future__ import annotations

from statistics import mean
from typing import Any


def build_anomaly_candidate_rows(
    *,
    event_rows: list[dict[str, Any]],
    baseline_rows: list[dict[str, Any]],
    observed_rows: list[dict[str, Any]],
    baseline_start: str,
    baseline_end: str,
    created_at: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    candidates: list[dict[str, Any]] = []
    review_seed_cases: list[dict[str, Any]] = []

    for index, event in enumerate(event_rows, start=1):
        candidate_id = f"AC-{index:04d}"
        event_observed_rows = [
            row
            for row in observed_rows
            if row["company_id"] == event["company_id"]
            and row["activity_type"] == event["activity_type"]
            and event["start_period"] <= row["period"] <= event["end_period"]
            and row["anomaly_event_id"] == event["anomaly_event_id"]
        ]
        if not event_observed_rows:
            continue

        first_observed = event_observed_rows[0]
        baseline_value = baseline_metric_value(
            baseline_rows=baseline_rows,
            company_id=event["company_id"],
            activity_type=event["activity_type"],
        )
        observed_value = observed_metric_value(event=event, observed_rows=event_observed_rows)
        delta_pct = percent_delta(baseline_value, observed_value)

        candidates.append(
            {
                "candidate_id": candidate_id,
                "company_id": event["company_id"],
                "site_id": first_observed["site_id"],
                "line_id": first_observed["line_id"],
                "meter_id": first_observed["meter_id"],
                "product_id": first_observed["product_id"],
                "activity_type": event["activity_type"],
                "period_start": event["start_period"],
                "period_end": event["end_period"],
                "metric": metric_for_event(event),
                "auto_status": auto_status_for_event(event),
                "score": score_for_event(event),
                "severity": str(event["severity"]).upper(),
                "reason_code": event["anomaly_type"],
                "baseline_value": baseline_value,
                "observed_value": observed_value,
                "delta_pct": delta_pct,
                "baseline_window_start": baseline_start,
                "baseline_window_end": baseline_end,
                "created_at": created_at,
            }
        )
        review_seed_cases.append(
            {
                "candidate_id": candidate_id,
                "expected_review_status": expected_review_status(event),
                "expected_resolution_status": expected_resolution_status(event),
                "visual_hint": visual_hint(event),
            }
        )

    return candidates, review_seed_cases


def baseline_metric_value(
    *,
    baseline_rows: list[dict[str, Any]],
    company_id: int,
    activity_type: str,
) -> float:
    values = [
        float(row["baseline_intensity"])
        for row in baseline_rows
        if row["company_id"] == company_id and row["activity_type"] == activity_type
    ]
    return round(mean(values), 6)


def observed_metric_value(*, event: dict[str, Any], observed_rows: list[dict[str, Any]]) -> float:
    if event["anomaly_type"] == "unit_error":
        values = [float(row["observed_amount"]) for row in observed_rows]
    else:
        values = [float(row["observed_intensity"]) for row in observed_rows]
    return round(max(values), 6)


def percent_delta(baseline_value: float, observed_value: float) -> float:
    if baseline_value == 0:
        return 0
    return round(((observed_value - baseline_value) / baseline_value) * 100, 3)


def metric_for_event(event: dict[str, Any]) -> str:
    if event["anomaly_type"] == "unit_error":
        return "data_quality"
    return f"{event['activity_type']}_intensity"


def auto_status_for_event(event: dict[str, Any]) -> str:
    if event["anomaly_type"] in {"missing", "unit_error", "period_error"}:
        return "AUTO_BLOCKED"
    return "AUTO_SUSPECTED"


def score_for_event(event: dict[str, Any]) -> float:
    if event["severity"] == "high":
        return 0.91
    if event["severity"] == "medium":
        return 0.74
    return 0.61


def expected_review_status(event: dict[str, Any]) -> str:
    if auto_status_for_event(event) == "AUTO_BLOCKED":
        return "NEEDS_EVIDENCE"
    return "HUMAN_CONFIRMED"


def expected_resolution_status(event: dict[str, Any]) -> str:
    if auto_status_for_event(event) == "AUTO_BLOCKED":
        return "RFI_PENDING"
    return "OPEN"


def visual_hint(event: dict[str, Any]) -> str:
    hints = {
        "intensity_spike": "생산량 변화로 설명되지 않는 intensity spike",
        "gradual_drift": "여러 달에 걸친 완만한 intensity drift",
        "unit_error": "단위 오류 가능성 때문에 자동 판정 차단",
    }
    return hints.get(event["anomaly_type"], f"{event['anomaly_type']} 검토 필요")
