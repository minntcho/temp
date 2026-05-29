from __future__ import annotations

DB_SEED_HEADERS: dict[str, list[str]] = {
    "companies.csv": ["company_id", "company_name", "tier_level"],
    "sites.csv": ["site_id", "company_id", "site_name", "is_active", "note"],
    "products.csv": ["product_id", "product_name", "company_id"],
    "submissions.csv": [
        "sub_id",
        "company_id",
        "product_id",
        "site_id",
        "workflow_status",
        "dqr_level",
        "dqr_reason",
        "rfi_reason",
        "submission_type",
        "allocation_method",
        "total_tco2eq",
        "reporting_month",
        "is_proxy",
    ],
    "activity_data.csv": [
        "act_id",
        "sub_id",
        "raw_input",
        "normalized_material",
        "raw_input_data",
        "total_power",
        "total_lng",
        "allocated_ratio",
    ],
    "validation_logs.csv": [
        "log_id",
        "sub_id",
        "raw_input",
        "ai_suggestion",
        "rfi_template_draft",
        "status",
    ],
}

SOURCE_TRACE_HEADERS: dict[str, list[str]] = {
    "source_to_seed_map.csv": [
        "run_id",
        "scenario_key",
        "source_type",
        "source_ref",
        "source_row_id",
        "seed_table",
        "seed_pk",
        "field_path",
        "expected_decision",
    ],
}

DB_SEED_FILES = tuple(DB_SEED_HEADERS.keys())
SOURCE_TRACE_FILES = tuple(SOURCE_TRACE_HEADERS.keys())
