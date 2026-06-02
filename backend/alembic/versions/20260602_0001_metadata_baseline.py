"""metadata baseline

Revision ID: 20260602_0001
Revises:
Create Date: 2026-06-02 13:59:17.527224

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa



revision: str = '20260602_0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Baseline generated from the current SQLAlchemy metadata snapshot.
    op.create_table('ai_assist_requests',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('request_id', sa.String(length=32), nullable=False),
    sa.Column('task_id', sa.String(length=32), nullable=False),
    sa.Column('target_type', sa.String(length=50), nullable=False),
    sa.Column('purpose', sa.String(length=80), nullable=False),
    sa.Column('requested_by', sa.String(length=100), nullable=False),
    sa.Column('requested_at', sa.String(length=32), nullable=False),
    sa.Column('input_snapshot_id', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=40), nullable=False),
    sa.Column('model_version', sa.String(length=80), nullable=False),
    sa.Column('prompt_version', sa.String(length=80), nullable=False),
    sa.Column('stale_reason', sa.String(length=120), nullable=True),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'request_id')
    )
    op.create_index(op.f('ix_ai_assist_requests_request_id'), 'ai_assist_requests', ['request_id'], unique=False)
    op.create_index(op.f('ix_ai_assist_requests_synthetic_bundle_id'), 'ai_assist_requests', ['synthetic_bundle_id'], unique=False)
    op.create_index(op.f('ix_ai_assist_requests_task_id'), 'ai_assist_requests', ['task_id'], unique=False)
    op.create_table('ai_assist_results',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('result_id', sa.String(length=32), nullable=False),
    sa.Column('request_id', sa.String(length=32), nullable=False),
    sa.Column('task_id', sa.String(length=32), nullable=False),
    sa.Column('completed_at', sa.String(length=32), nullable=False),
    sa.Column('recommended_action', sa.String(length=80), nullable=False),
    sa.Column('candidate_ranking', sa.JSON(), nullable=False),
    sa.Column('evidence_backed_findings', sa.JSON(), nullable=False),
    sa.Column('inferences', sa.JSON(), nullable=False),
    sa.Column('missing_information', sa.JSON(), nullable=False),
    sa.Column('rfi_draft', sa.Text(), nullable=True),
    sa.Column('warnings', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'result_id')
    )
    op.create_index(op.f('ix_ai_assist_results_request_id'), 'ai_assist_results', ['request_id'], unique=False)
    op.create_index(op.f('ix_ai_assist_results_result_id'), 'ai_assist_results', ['result_id'], unique=False)
    op.create_index(op.f('ix_ai_assist_results_synthetic_bundle_id'), 'ai_assist_results', ['synthetic_bundle_id'], unique=False)
    op.create_index(op.f('ix_ai_assist_results_task_id'), 'ai_assist_results', ['task_id'], unique=False)
    op.create_table('analysis_applied_results',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('applied_id', sa.String(length=32), nullable=False),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=False),
    sa.Column('queue_item_id', sa.String(length=32), nullable=False),
    sa.Column('initial_result_id', sa.String(length=32), nullable=False),
    sa.Column('applied_value', sa.String(length=100), nullable=True),
    sa.Column('applied_unit', sa.String(length=40), nullable=True),
    sa.Column('applied_policy', sa.String(length=80), nullable=False),
    sa.Column('applied_by', sa.String(length=100), nullable=False),
    sa.Column('applied_at', sa.String(length=32), nullable=False),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'applied_id')
    )
    op.create_index(op.f('ix_analysis_applied_results_analysis_run_id'), 'analysis_applied_results', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_analysis_applied_results_applied_id'), 'analysis_applied_results', ['applied_id'], unique=False)
    op.create_index(op.f('ix_analysis_applied_results_initial_result_id'), 'analysis_applied_results', ['initial_result_id'], unique=False)
    op.create_index(op.f('ix_analysis_applied_results_queue_item_id'), 'analysis_applied_results', ['queue_item_id'], unique=False)
    op.create_index(op.f('ix_analysis_applied_results_synthetic_bundle_id'), 'analysis_applied_results', ['synthetic_bundle_id'], unique=False)
    op.create_table('analysis_review_events',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('review_event_id', sa.String(length=32), nullable=False),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=False),
    sa.Column('queue_item_id', sa.String(length=32), nullable=False),
    sa.Column('reviewer_id', sa.String(length=100), nullable=False),
    sa.Column('action', sa.String(length=60), nullable=False),
    sa.Column('review_status', sa.String(length=40), nullable=False),
    sa.Column('resolution_status', sa.String(length=40), nullable=False),
    sa.Column('review_reason', sa.String(length=120), nullable=True),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('created_at', sa.String(length=32), nullable=False),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'review_event_id')
    )
    op.create_index(op.f('ix_analysis_review_events_analysis_run_id'), 'analysis_review_events', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_analysis_review_events_queue_item_id'), 'analysis_review_events', ['queue_item_id'], unique=False)
    op.create_index(op.f('ix_analysis_review_events_review_event_id'), 'analysis_review_events', ['review_event_id'], unique=False)
    op.create_index(op.f('ix_analysis_review_events_synthetic_bundle_id'), 'analysis_review_events', ['synthetic_bundle_id'], unique=False)
    op.create_table('analysis_review_queue_items',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('queue_item_id', sa.String(length=32), nullable=False),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=False),
    sa.Column('initial_result_id', sa.String(length=32), nullable=False),
    sa.Column('target_type', sa.String(length=50), nullable=False),
    sa.Column('target_id', sa.String(length=100), nullable=False),
    sa.Column('item_type', sa.String(length=50), nullable=False),
    sa.Column('auto_status', sa.String(length=32), nullable=False),
    sa.Column('review_status', sa.String(length=32), nullable=False),
    sa.Column('resolution_status', sa.String(length=32), nullable=False),
    sa.Column('assigned_to', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.String(length=32), nullable=False),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'queue_item_id')
    )
    op.create_index(op.f('ix_analysis_review_queue_items_analysis_run_id'), 'analysis_review_queue_items', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_analysis_review_queue_items_initial_result_id'), 'analysis_review_queue_items', ['initial_result_id'], unique=False)
    op.create_index(op.f('ix_analysis_review_queue_items_queue_item_id'), 'analysis_review_queue_items', ['queue_item_id'], unique=False)
    op.create_index(op.f('ix_analysis_review_queue_items_synthetic_bundle_id'), 'analysis_review_queue_items', ['synthetic_bundle_id'], unique=False)
    op.create_table('analysis_runs',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=False),
    sa.Column('artifact_run_id', sa.String(length=100), nullable=False),
    sa.Column('profile_name', sa.String(length=100), nullable=False),
    sa.Column('input_source', sa.String(length=50), nullable=False),
    sa.Column('started_at', sa.String(length=32), nullable=False),
    sa.Column('finished_at', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'analysis_run_id')
    )
    op.create_index(op.f('ix_analysis_runs_analysis_run_id'), 'analysis_runs', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_analysis_runs_synthetic_bundle_id'), 'analysis_runs', ['synthetic_bundle_id'], unique=False)
    op.create_table('companies',
    sa.Column('company_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('company_name', sa.String(length=100), nullable=False),
    sa.Column('tier_level', sa.Integer(), nullable=True),
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=True),
    sa.PrimaryKeyConstraint('company_id')
    )
    op.create_index(op.f('ix_companies_company_id'), 'companies', ['company_id'], unique=False)
    op.create_index(op.f('ix_companies_synthetic_bundle_id'), 'companies', ['synthetic_bundle_id'], unique=False)
    op.create_table('emission_factors',
    sa.Column('ef_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('code', sa.String(length=50), nullable=True),
    sa.Column('category', sa.String(length=30), nullable=True),
    sa.Column('value', sa.Float(), nullable=False),
    sa.Column('unit', sa.String(length=30), nullable=True),
    sa.Column('region', sa.String(length=20), nullable=True),
    sa.Column('source', sa.String(length=100), nullable=True),
    sa.Column('valid_from', sa.DateTime(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.PrimaryKeyConstraint('ef_id'),
    sa.UniqueConstraint('code')
    )
    op.create_index(op.f('ix_emission_factors_ef_id'), 'emission_factors', ['ef_id'], unique=False)
    op.create_table('initial_analysis_results',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('initial_result_id', sa.String(length=32), nullable=False),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=False),
    sa.Column('target_type', sa.String(length=50), nullable=False),
    sa.Column('target_id', sa.String(length=100), nullable=False),
    sa.Column('raw_value', sa.String(length=100), nullable=True),
    sa.Column('normalized_value', sa.String(length=100), nullable=True),
    sa.Column('metric', sa.String(length=100), nullable=False),
    sa.Column('auto_status', sa.String(length=32), nullable=False),
    sa.Column('score', sa.Float(), nullable=True),
    sa.Column('severity', sa.String(length=32), nullable=False),
    sa.Column('reason_code', sa.String(length=100), nullable=False),
    sa.Column('proxy_used', sa.Boolean(), nullable=False),
    sa.Column('proxy_value', sa.String(length=100), nullable=True),
    sa.Column('proxy_reason', sa.String(length=100), nullable=True),
    sa.Column('created_at', sa.String(length=32), nullable=False),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'initial_result_id')
    )
    op.create_index(op.f('ix_initial_analysis_results_analysis_run_id'), 'initial_analysis_results', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_initial_analysis_results_initial_result_id'), 'initial_analysis_results', ['initial_result_id'], unique=False)
    op.create_index(op.f('ix_initial_analysis_results_synthetic_bundle_id'), 'initial_analysis_results', ['synthetic_bundle_id'], unique=False)
    op.create_table('roles',
    sa.Column('role_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('role_name', sa.String(length=50), nullable=False),
    sa.PrimaryKeyConstraint('role_id'),
    sa.UniqueConstraint('role_name')
    )
    op.create_index(op.f('ix_roles_role_id'), 'roles', ['role_id'], unique=False)
    op.create_table('synthetic_import_batches',
    sa.Column('bundle_id', sa.String(length=100), nullable=False),
    sa.Column('manifest_hash', sa.String(length=64), nullable=False),
    sa.Column('import_policy', sa.String(length=50), nullable=False),
    sa.Column('import_status', sa.String(length=20), nullable=False),
    sa.Column('imported_at', sa.DateTime(), nullable=False),
    sa.Column('row_counts', sa.JSON(), nullable=False),
    sa.Column('error_summary', sa.Text(), nullable=True),
    sa.PrimaryKeyConstraint('bundle_id')
    )
    op.create_index(op.f('ix_synthetic_import_batches_bundle_id'), 'synthetic_import_batches', ['bundle_id'], unique=False)
    op.create_table('products',
    sa.Column('product_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('product_name', sa.String(length=100), nullable=False),
    sa.Column('company_id', sa.Integer(), nullable=True),
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=True),
    sa.ForeignKeyConstraint(['company_id'], ['companies.company_id'], ),
    sa.PrimaryKeyConstraint('product_id')
    )
    op.create_index(op.f('ix_products_product_id'), 'products', ['product_id'], unique=False)
    op.create_index(op.f('ix_products_synthetic_bundle_id'), 'products', ['synthetic_bundle_id'], unique=False)
    op.create_table('sites',
    sa.Column('site_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('company_id', sa.Integer(), nullable=True),
    sa.Column('site_name', sa.String(length=100), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.Column('note', sa.String(length=255), nullable=True),
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=True),
    sa.ForeignKeyConstraint(['company_id'], ['companies.company_id'], ),
    sa.PrimaryKeyConstraint('site_id')
    )
    op.create_index(op.f('ix_sites_site_id'), 'sites', ['site_id'], unique=False)
    op.create_index(op.f('ix_sites_synthetic_bundle_id'), 'sites', ['synthetic_bundle_id'], unique=False)
    op.create_table('users',
    sa.Column('user_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('email', sa.String(length=100), nullable=False),
    sa.Column('hashed_password', sa.String(length=255), nullable=False),
    sa.Column('company_id', sa.Integer(), nullable=True),
    sa.Column('role_id', sa.Integer(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=True),
    sa.ForeignKeyConstraint(['company_id'], ['companies.company_id'], ),
    sa.ForeignKeyConstraint(['role_id'], ['roles.role_id'], ),
    sa.PrimaryKeyConstraint('user_id')
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_index(op.f('ix_users_user_id'), 'users', ['user_id'], unique=False)
    op.create_table('campaigns',
    sa.Column('campaign_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('campaign_code', sa.String(length=50), nullable=True),
    sa.Column('target_sku', sa.String(length=50), nullable=True),
    sa.Column('target_qty', sa.Integer(), nullable=True),
    sa.Column('pack_capacity_kwh', sa.Float(), nullable=True),
    sa.Column('site_id', sa.Integer(), nullable=True),
    sa.Column('deadline', sa.DateTime(), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['site_id'], ['sites.site_id'], ),
    sa.PrimaryKeyConstraint('campaign_id'),
    sa.UniqueConstraint('campaign_code')
    )
    op.create_index(op.f('ix_campaigns_campaign_id'), 'campaigns', ['campaign_id'], unique=False)
    op.create_table('product_structures',
    sa.Column('struct_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('parent_product_id', sa.Integer(), nullable=True),
    sa.Column('child_product_id', sa.Integer(), nullable=True),
    sa.Column('quantity', sa.Float(), nullable=True),
    sa.Column('required_mass_ton', sa.Float(), nullable=True),
    sa.Column('yield_loss_rate', sa.Float(), nullable=True),
    sa.ForeignKeyConstraint(['child_product_id'], ['products.product_id'], ),
    sa.ForeignKeyConstraint(['parent_product_id'], ['products.product_id'], ),
    sa.PrimaryKeyConstraint('struct_id')
    )
    op.create_index(op.f('ix_product_structures_struct_id'), 'product_structures', ['struct_id'], unique=False)
    op.create_table('rollup_snapshots',
    sa.Column('snapshot_id', sa.String(length=32), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('owner_org_id', sa.Integer(), nullable=True),
    sa.Column('reporting_period', sa.String(length=7), nullable=False),
    sa.Column('total_tco2eq', sa.Float(), nullable=False),
    sa.Column('direct_combustion_tco2eq', sa.Float(), nullable=False),
    sa.Column('purchased_energy_tco2eq', sa.Float(), nullable=False),
    sa.Column('upstream_embodied_tco2eq', sa.Float(), nullable=False),
    sa.Column('proxy_estimated_tco2eq', sa.Float(), nullable=False),
    sa.Column('status', sa.String(length=40), nullable=False),
    sa.Column('created_by', sa.String(length=100), nullable=False),
    sa.Column('created_at', sa.String(length=32), nullable=False),
    sa.Column('status_changed_by', sa.String(length=100), nullable=True),
    sa.Column('status_changed_at', sa.String(length=32), nullable=True),
    sa.ForeignKeyConstraint(['owner_org_id'], ['companies.company_id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.product_id'], ),
    sa.PrimaryKeyConstraint('snapshot_id')
    )
    op.create_index(op.f('ix_rollup_snapshots_owner_org_id'), 'rollup_snapshots', ['owner_org_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshots_product_id'), 'rollup_snapshots', ['product_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshots_reporting_period'), 'rollup_snapshots', ['reporting_period'], unique=False)
    op.create_index(op.f('ix_rollup_snapshots_snapshot_id'), 'rollup_snapshots', ['snapshot_id'], unique=False)
    op.create_table('rollup_snapshot_status_events',
    sa.Column('event_id', sa.String(length=32), nullable=False),
    sa.Column('snapshot_id', sa.String(length=32), nullable=False),
    sa.Column('from_status', sa.String(length=40), nullable=False),
    sa.Column('to_status', sa.String(length=40), nullable=False),
    sa.Column('actor', sa.String(length=100), nullable=False),
    sa.Column('reason', sa.Text(), nullable=True),
    sa.Column('replacement_snapshot_id', sa.String(length=32), nullable=True),
    sa.Column('created_at', sa.String(length=32), nullable=False),
    sa.ForeignKeyConstraint(['replacement_snapshot_id'], ['rollup_snapshots.snapshot_id'], ),
    sa.ForeignKeyConstraint(['snapshot_id'], ['rollup_snapshots.snapshot_id'], ),
    sa.PrimaryKeyConstraint('event_id')
    )
    op.create_index(op.f('ix_rollup_snapshot_status_events_event_id'), 'rollup_snapshot_status_events', ['event_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshot_status_events_replacement_snapshot_id'), 'rollup_snapshot_status_events', ['replacement_snapshot_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshot_status_events_snapshot_id'), 'rollup_snapshot_status_events', ['snapshot_id'], unique=False)
    op.create_table('submissions',
    sa.Column('sub_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('company_id', sa.Integer(), nullable=True),
    sa.Column('product_id', sa.Integer(), nullable=True),
    sa.Column('campaign_id', sa.Integer(), nullable=True),
    sa.Column('site_id', sa.Integer(), nullable=True),
    sa.Column('workflow_status', sa.String(length=20), nullable=True),
    sa.Column('dqr_level', sa.String(length=10), nullable=True),
    sa.Column('dqr_reason', sa.String(length=255), nullable=True),
    sa.Column('rfi_reason', sa.Text(), nullable=True),
    sa.Column('submission_type', sa.String(length=20), nullable=True),
    sa.Column('allocation_method', sa.String(length=20), nullable=True),
    sa.Column('total_tco2eq', sa.Float(), nullable=True),
    sa.Column('reporting_month', sa.String(length=7), nullable=False),
    sa.Column('deadline', sa.DateTime(), nullable=True),
    sa.Column('is_proxy', sa.Boolean(), nullable=True),
    sa.Column('factor_snapshot', sa.JSON(), nullable=True),
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=True),
    sa.ForeignKeyConstraint(['campaign_id'], ['campaigns.campaign_id'], ),
    sa.ForeignKeyConstraint(['company_id'], ['companies.company_id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.product_id'], ),
    sa.ForeignKeyConstraint(['site_id'], ['sites.site_id'], ),
    sa.PrimaryKeyConstraint('sub_id')
    )
    op.create_index(op.f('ix_submissions_sub_id'), 'submissions', ['sub_id'], unique=False)
    op.create_index(op.f('ix_submissions_synthetic_bundle_id'), 'submissions', ['synthetic_bundle_id'], unique=False)
    op.create_table('accepted_emissions',
    sa.Column('accepted_emission_id', sa.String(length=32), nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=True),
    sa.Column('company_id', sa.Integer(), nullable=True),
    sa.Column('reporting_month', sa.String(length=7), nullable=False),
    sa.Column('value_tco2eq', sa.Float(), nullable=False),
    sa.Column('value_source', sa.String(length=80), nullable=False),
    sa.Column('source_authority', sa.String(length=120), nullable=False),
    sa.Column('accepted_by', sa.String(length=100), nullable=False),
    sa.Column('accepted_at', sa.String(length=32), nullable=False),
    sa.Column('acceptance_basis', sa.JSON(), nullable=False),
    sa.Column('lifecycle_status', sa.String(length=40), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['company_id'], ['companies.company_id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.product_id'], ),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('accepted_emission_id')
    )
    op.create_index(op.f('ix_accepted_emissions_accepted_emission_id'), 'accepted_emissions', ['accepted_emission_id'], unique=False)
    op.create_index(op.f('ix_accepted_emissions_company_id'), 'accepted_emissions', ['company_id'], unique=False)
    op.create_index(op.f('ix_accepted_emissions_product_id'), 'accepted_emissions', ['product_id'], unique=False)
    op.create_index(op.f('ix_accepted_emissions_reporting_month'), 'accepted_emissions', ['reporting_month'], unique=False)
    op.create_index(op.f('ix_accepted_emissions_sub_id'), 'accepted_emissions', ['sub_id'], unique=False)
    op.create_table('activity_data',
    sa.Column('act_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=True),
    sa.Column('raw_input', sa.String(length=100), nullable=True),
    sa.Column('normalized_material', sa.String(length=100), nullable=True),
    sa.Column('raw_input_data', sa.Float(), nullable=True),
    sa.Column('total_power', sa.Float(), nullable=True),
    sa.Column('total_lng', sa.Float(), nullable=True),
    sa.Column('allocated_ratio', sa.Float(), nullable=True),
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=True),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('act_id')
    )
    op.create_index(op.f('ix_activity_data_act_id'), 'activity_data', ['act_id'], unique=False)
    op.create_index(op.f('ix_activity_data_synthetic_bundle_id'), 'activity_data', ['synthetic_bundle_id'], unique=False)
    op.create_table('audit_logs',
    sa.Column('audit_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=True),
    sa.Column('snapshot_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('audit_id'),
    sa.UniqueConstraint('sub_id')
    )
    op.create_index(op.f('ix_audit_logs_audit_id'), 'audit_logs', ['audit_id'], unique=False)
    op.create_table('audit_trail',
    sa.Column('audit_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=True),
    sa.Column('snapshot_json', sa.Text(), nullable=False),
    sa.Column('applied_ef', sa.Text(), nullable=False),
    sa.Column('payload_hash_sha256', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('audit_id'),
    sa.UniqueConstraint('sub_id')
    )
    op.create_index(op.f('ix_audit_trail_audit_id'), 'audit_trail', ['audit_id'], unique=False)
    op.create_table('composition_recipes',
    sa.Column('recipe_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=True),
    sa.Column('mineral', sa.String(length=20), nullable=True),
    sa.Column('ratio', sa.Float(), nullable=True),
    sa.Column('mineral_ef', sa.Float(), nullable=True),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('recipe_id')
    )
    op.create_index(op.f('ix_composition_recipes_recipe_id'), 'composition_recipes', ['recipe_id'], unique=False)
    op.create_table('epd_certificates',
    sa.Column('epd_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=True),
    sa.Column('file_path', sa.String(length=255), nullable=True),
    sa.Column('issuer', sa.String(length=100), nullable=True),
    sa.Column('valid_until', sa.DateTime(), nullable=True),
    sa.Column('boundary', sa.String(length=50), nullable=True),
    sa.Column('epd_ef', sa.Float(), nullable=True),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('epd_id'),
    sa.UniqueConstraint('sub_id')
    )
    op.create_index(op.f('ix_epd_certificates_epd_id'), 'epd_certificates', ['epd_id'], unique=False)
    op.create_table('validation_logs',
    sa.Column('log_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('sub_id', sa.Integer(), nullable=True),
    sa.Column('raw_input', sa.String(length=100), nullable=True),
    sa.Column('ai_suggestion', sa.String(length=100), nullable=True),
    sa.Column('rfi_template_draft', sa.Text(), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=True),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=True),
    sa.Column('queue_item_id', sa.String(length=32), nullable=True),
    sa.ForeignKeyConstraint(['sub_id'], ['submissions.sub_id'], ),
    sa.PrimaryKeyConstraint('log_id')
    )
    op.create_index(op.f('ix_validation_logs_analysis_run_id'), 'validation_logs', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_validation_logs_log_id'), 'validation_logs', ['log_id'], unique=False)
    op.create_index(op.f('ix_validation_logs_queue_item_id'), 'validation_logs', ['queue_item_id'], unique=False)
    op.create_index(op.f('ix_validation_logs_synthetic_bundle_id'), 'validation_logs', ['synthetic_bundle_id'], unique=False)
    op.create_table('activity_lines',
    sa.Column('line_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('act_id', sa.Integer(), nullable=True),
    sa.Column('line_name', sa.String(length=50), nullable=True),
    sa.Column('is_target', sa.Boolean(), nullable=True),
    sa.Column('mass_ton', sa.Float(), nullable=True),
    sa.Column('retention_h', sa.Float(), nullable=True),
    sa.Column('weight', sa.Float(), nullable=True),
    sa.ForeignKeyConstraint(['act_id'], ['activity_data.act_id'], ),
    sa.PrimaryKeyConstraint('line_id')
    )
    op.create_index(op.f('ix_activity_lines_line_id'), 'activity_lines', ['line_id'], unique=False)
    op.create_table('rollup_snapshot_items',
    sa.Column('snapshot_item_id', sa.String(length=32), nullable=False),
    sa.Column('snapshot_id', sa.String(length=32), nullable=False),
    sa.Column('accepted_emission_id', sa.String(length=32), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('source_org_id', sa.Integer(), nullable=True),
    sa.Column('bom_edge_id', sa.String(length=32), nullable=True),
    sa.Column('bom_quantity', sa.Float(), nullable=False),
    sa.Column('bom_unit', sa.String(length=40), nullable=False),
    sa.Column('scaled_value_tco2eq', sa.Float(), nullable=False),
    sa.Column('bucket', sa.String(length=80), nullable=False),
    sa.Column('included_by', sa.String(length=100), nullable=False),
    sa.Column('included_at', sa.String(length=32), nullable=False),
    sa.ForeignKeyConstraint(['accepted_emission_id'], ['accepted_emissions.accepted_emission_id'], ),
    sa.ForeignKeyConstraint(['product_id'], ['products.product_id'], ),
    sa.ForeignKeyConstraint(['snapshot_id'], ['rollup_snapshots.snapshot_id'], ),
    sa.ForeignKeyConstraint(['source_org_id'], ['companies.company_id'], ),
    sa.PrimaryKeyConstraint('snapshot_item_id')
    )
    op.create_index(op.f('ix_rollup_snapshot_items_accepted_emission_id'), 'rollup_snapshot_items', ['accepted_emission_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshot_items_product_id'), 'rollup_snapshot_items', ['product_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshot_items_snapshot_id'), 'rollup_snapshot_items', ['snapshot_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshot_items_snapshot_item_id'), 'rollup_snapshot_items', ['snapshot_item_id'], unique=False)
    op.create_index(op.f('ix_rollup_snapshot_items_source_org_id'), 'rollup_snapshot_items', ['source_org_id'], unique=False)
    op.create_table('x_resolution_tasks',
    sa.Column('synthetic_bundle_id', sa.String(length=100), nullable=False),
    sa.Column('task_id', sa.String(length=32), nullable=False),
    sa.Column('x_type', sa.String(length=50), nullable=False),
    sa.Column('raw_value', sa.String(length=100), nullable=True),
    sa.Column('target_governance_id_type', sa.String(length=50), nullable=False),
    sa.Column('program_status', sa.String(length=32), nullable=False),
    sa.Column('failure_reason', sa.String(length=80), nullable=False),
    sa.Column('candidate_count', sa.Integer(), nullable=False),
    sa.Column('ai_recommendation', sa.String(length=40), nullable=False),
    sa.Column('ai_request_status', sa.String(length=40), nullable=False),
    sa.Column('review_status', sa.String(length=40), nullable=False),
    sa.Column('apply_status', sa.String(length=40), nullable=False),
    sa.Column('impact_level', sa.String(length=20), nullable=False),
    sa.Column('analysis_run_id', sa.String(length=32), nullable=False),
    sa.Column('queue_item_id', sa.String(length=32), nullable=False),
    sa.Column('validation_log_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.String(length=32), nullable=False),
    sa.ForeignKeyConstraint(['validation_log_id'], ['validation_logs.log_id'], ),
    sa.PrimaryKeyConstraint('synthetic_bundle_id', 'task_id')
    )
    op.create_index(op.f('ix_x_resolution_tasks_analysis_run_id'), 'x_resolution_tasks', ['analysis_run_id'], unique=False)
    op.create_index(op.f('ix_x_resolution_tasks_queue_item_id'), 'x_resolution_tasks', ['queue_item_id'], unique=False)
    op.create_index(op.f('ix_x_resolution_tasks_synthetic_bundle_id'), 'x_resolution_tasks', ['synthetic_bundle_id'], unique=False)
    op.create_index(op.f('ix_x_resolution_tasks_task_id'), 'x_resolution_tasks', ['task_id'], unique=False)
    op.create_index(op.f('ix_x_resolution_tasks_validation_log_id'), 'x_resolution_tasks', ['validation_log_id'], unique=False)


def downgrade() -> None:
    # Drop the baseline schema snapshot in reverse dependency order.
    op.drop_index(op.f('ix_x_resolution_tasks_validation_log_id'), table_name='x_resolution_tasks')
    op.drop_index(op.f('ix_x_resolution_tasks_task_id'), table_name='x_resolution_tasks')
    op.drop_index(op.f('ix_x_resolution_tasks_synthetic_bundle_id'), table_name='x_resolution_tasks')
    op.drop_index(op.f('ix_x_resolution_tasks_queue_item_id'), table_name='x_resolution_tasks')
    op.drop_index(op.f('ix_x_resolution_tasks_analysis_run_id'), table_name='x_resolution_tasks')
    op.drop_table('x_resolution_tasks')
    op.drop_index(op.f('ix_rollup_snapshot_items_source_org_id'), table_name='rollup_snapshot_items')
    op.drop_index(op.f('ix_rollup_snapshot_items_snapshot_item_id'), table_name='rollup_snapshot_items')
    op.drop_index(op.f('ix_rollup_snapshot_items_snapshot_id'), table_name='rollup_snapshot_items')
    op.drop_index(op.f('ix_rollup_snapshot_items_product_id'), table_name='rollup_snapshot_items')
    op.drop_index(op.f('ix_rollup_snapshot_items_accepted_emission_id'), table_name='rollup_snapshot_items')
    op.drop_table('rollup_snapshot_items')
    op.drop_index(op.f('ix_activity_lines_line_id'), table_name='activity_lines')
    op.drop_table('activity_lines')
    op.drop_index(op.f('ix_validation_logs_synthetic_bundle_id'), table_name='validation_logs')
    op.drop_index(op.f('ix_validation_logs_queue_item_id'), table_name='validation_logs')
    op.drop_index(op.f('ix_validation_logs_log_id'), table_name='validation_logs')
    op.drop_index(op.f('ix_validation_logs_analysis_run_id'), table_name='validation_logs')
    op.drop_table('validation_logs')
    op.drop_index(op.f('ix_epd_certificates_epd_id'), table_name='epd_certificates')
    op.drop_table('epd_certificates')
    op.drop_index(op.f('ix_composition_recipes_recipe_id'), table_name='composition_recipes')
    op.drop_table('composition_recipes')
    op.drop_index(op.f('ix_audit_trail_audit_id'), table_name='audit_trail')
    op.drop_table('audit_trail')
    op.drop_index(op.f('ix_audit_logs_audit_id'), table_name='audit_logs')
    op.drop_table('audit_logs')
    op.drop_index(op.f('ix_activity_data_synthetic_bundle_id'), table_name='activity_data')
    op.drop_index(op.f('ix_activity_data_act_id'), table_name='activity_data')
    op.drop_table('activity_data')
    op.drop_index(op.f('ix_accepted_emissions_sub_id'), table_name='accepted_emissions')
    op.drop_index(op.f('ix_accepted_emissions_reporting_month'), table_name='accepted_emissions')
    op.drop_index(op.f('ix_accepted_emissions_product_id'), table_name='accepted_emissions')
    op.drop_index(op.f('ix_accepted_emissions_company_id'), table_name='accepted_emissions')
    op.drop_index(op.f('ix_accepted_emissions_accepted_emission_id'), table_name='accepted_emissions')
    op.drop_table('accepted_emissions')
    op.drop_index(op.f('ix_submissions_synthetic_bundle_id'), table_name='submissions')
    op.drop_index(op.f('ix_submissions_sub_id'), table_name='submissions')
    op.drop_table('submissions')
    op.drop_index(op.f('ix_rollup_snapshot_status_events_snapshot_id'), table_name='rollup_snapshot_status_events')
    op.drop_index(op.f('ix_rollup_snapshot_status_events_replacement_snapshot_id'), table_name='rollup_snapshot_status_events')
    op.drop_index(op.f('ix_rollup_snapshot_status_events_event_id'), table_name='rollup_snapshot_status_events')
    op.drop_table('rollup_snapshot_status_events')
    op.drop_index(op.f('ix_rollup_snapshots_snapshot_id'), table_name='rollup_snapshots')
    op.drop_index(op.f('ix_rollup_snapshots_reporting_period'), table_name='rollup_snapshots')
    op.drop_index(op.f('ix_rollup_snapshots_product_id'), table_name='rollup_snapshots')
    op.drop_index(op.f('ix_rollup_snapshots_owner_org_id'), table_name='rollup_snapshots')
    op.drop_table('rollup_snapshots')
    op.drop_index(op.f('ix_product_structures_struct_id'), table_name='product_structures')
    op.drop_table('product_structures')
    op.drop_index(op.f('ix_campaigns_campaign_id'), table_name='campaigns')
    op.drop_table('campaigns')
    op.drop_index(op.f('ix_users_user_id'), table_name='users')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_sites_synthetic_bundle_id'), table_name='sites')
    op.drop_index(op.f('ix_sites_site_id'), table_name='sites')
    op.drop_table('sites')
    op.drop_index(op.f('ix_products_synthetic_bundle_id'), table_name='products')
    op.drop_index(op.f('ix_products_product_id'), table_name='products')
    op.drop_table('products')
    op.drop_index(op.f('ix_synthetic_import_batches_bundle_id'), table_name='synthetic_import_batches')
    op.drop_table('synthetic_import_batches')
    op.drop_index(op.f('ix_roles_role_id'), table_name='roles')
    op.drop_table('roles')
    op.drop_index(op.f('ix_initial_analysis_results_synthetic_bundle_id'), table_name='initial_analysis_results')
    op.drop_index(op.f('ix_initial_analysis_results_initial_result_id'), table_name='initial_analysis_results')
    op.drop_index(op.f('ix_initial_analysis_results_analysis_run_id'), table_name='initial_analysis_results')
    op.drop_table('initial_analysis_results')
    op.drop_index(op.f('ix_emission_factors_ef_id'), table_name='emission_factors')
    op.drop_table('emission_factors')
    op.drop_index(op.f('ix_companies_synthetic_bundle_id'), table_name='companies')
    op.drop_index(op.f('ix_companies_company_id'), table_name='companies')
    op.drop_table('companies')
    op.drop_index(op.f('ix_analysis_runs_synthetic_bundle_id'), table_name='analysis_runs')
    op.drop_index(op.f('ix_analysis_runs_analysis_run_id'), table_name='analysis_runs')
    op.drop_table('analysis_runs')
    op.drop_index(op.f('ix_analysis_review_queue_items_synthetic_bundle_id'), table_name='analysis_review_queue_items')
    op.drop_index(op.f('ix_analysis_review_queue_items_queue_item_id'), table_name='analysis_review_queue_items')
    op.drop_index(op.f('ix_analysis_review_queue_items_initial_result_id'), table_name='analysis_review_queue_items')
    op.drop_index(op.f('ix_analysis_review_queue_items_analysis_run_id'), table_name='analysis_review_queue_items')
    op.drop_table('analysis_review_queue_items')
    op.drop_index(op.f('ix_analysis_review_events_synthetic_bundle_id'), table_name='analysis_review_events')
    op.drop_index(op.f('ix_analysis_review_events_review_event_id'), table_name='analysis_review_events')
    op.drop_index(op.f('ix_analysis_review_events_queue_item_id'), table_name='analysis_review_events')
    op.drop_index(op.f('ix_analysis_review_events_analysis_run_id'), table_name='analysis_review_events')
    op.drop_table('analysis_review_events')
    op.drop_index(op.f('ix_analysis_applied_results_synthetic_bundle_id'), table_name='analysis_applied_results')
    op.drop_index(op.f('ix_analysis_applied_results_queue_item_id'), table_name='analysis_applied_results')
    op.drop_index(op.f('ix_analysis_applied_results_initial_result_id'), table_name='analysis_applied_results')
    op.drop_index(op.f('ix_analysis_applied_results_applied_id'), table_name='analysis_applied_results')
    op.drop_index(op.f('ix_analysis_applied_results_analysis_run_id'), table_name='analysis_applied_results')
    op.drop_table('analysis_applied_results')
    op.drop_index(op.f('ix_ai_assist_results_task_id'), table_name='ai_assist_results')
    op.drop_index(op.f('ix_ai_assist_results_synthetic_bundle_id'), table_name='ai_assist_results')
    op.drop_index(op.f('ix_ai_assist_results_result_id'), table_name='ai_assist_results')
    op.drop_index(op.f('ix_ai_assist_results_request_id'), table_name='ai_assist_results')
    op.drop_table('ai_assist_results')
    op.drop_index(op.f('ix_ai_assist_requests_task_id'), table_name='ai_assist_requests')
    op.drop_index(op.f('ix_ai_assist_requests_synthetic_bundle_id'), table_name='ai_assist_requests')
    op.drop_index(op.f('ix_ai_assist_requests_request_id'), table_name='ai_assist_requests')
    op.drop_table('ai_assist_requests')
