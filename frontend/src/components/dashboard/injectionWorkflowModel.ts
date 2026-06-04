import type { AnomalyCandidate } from './anomalyReviewModel';
import type { AnalysisComparison, ReviewCandidate, ReviewQueueViewItem } from './reviewQueueModel';

export interface EmissionDeltaReason {
  queue_item_id: string;
  label: string;
  delta_tco2e: number;
  policy: string;
}

export interface EmissionComparisonPoint {
  month: string;
  month_label: string;
  initial_tco2e: number;
  applied_tco2e: number;
  delta_tco2e: number;
  changed_queue_items: number;
  reasons: EmissionDeltaReason[];
}

export interface InjectionReviewQueueRow {
  queue_item_id: string;
  effect_type: string;
  item_type: 'PROXY_REVIEW' | 'ANOMALY_REVIEW' | 'FIELD_REVIEW';
  auto_status: 'AUTO_WATCH' | 'AUTO_SUSPECTED' | 'AUTO_BLOCKED';
  target_label: string;
  reason: string;
}

export interface InjectionBatchRun {
  batch_id: string;
  analysis_run_id: string;
  period: string;
  period_label: string;
  scenario_id: string;
  random_seed: number;
  submitted_row_count: number;
  initial_result_count: number;
  queue_item_count: number;
  status: 'ANALYZED';
  queue_rows: InjectionReviewQueueRow[];
  emission_point: EmissionComparisonPoint;
}

export interface InjectionWorkflowState {
  baseline_seed_id: string;
  activeBatchIndex: number;
  currentBatch: InjectionBatchRun | null;
  appliedBatches: InjectionBatchRun[];
  availableBatches: InjectionBatchRun[];
}

export interface InjectionWorkflowSummary {
  seedLabel: string;
  batchLabel: string;
  analysisRunLabel: string;
  injectedBatchCount: number;
  submittedRowCount: number;
  initialResultCount: number;
  queueItemCount: number;
}

export type InjectedReviewAction =
  | 'ACCEPT_PROXY'
  | 'CONFIRM'
  | 'DISMISS'
  | 'REQUEST_EVIDENCE'
  | 'ACCEPT_EXCEPTION';

export interface InjectionReviewEvent {
  review_event_id: string;
  sequence: number;
  queue_item_id: string;
  analysis_run_id: string;
  batch_id: string;
  action: InjectedReviewAction;
  review_status: string;
  resolution_status: string;
  applied_policy: string;
  created_at: string;
}

export type InjectionReviewEventMap = Record<string, InjectionReviewEvent>;

export interface InjectionAppliedResult {
  applied_id: string;
  queue_item_id: string;
  analysis_run_id: string;
  batch_id: string;
  applied_value: string;
  applied_unit: 'tCO2e';
  applied_policy: string;
  applied_at: string;
}

export const DEMO_INJECTION_BATCH_RUNS: InjectionBatchRun[] = [
  {
    batch_id: 'IB-202606-0042',
    analysis_run_id: 'AR-0002',
    period: '2026-06',
    period_label: '6월',
    scenario_id: 'SCN-monthly-variation',
    random_seed: 42,
    submitted_row_count: 4,
    initial_result_count: 4,
    queue_item_count: 3,
    status: 'ANALYZED',
    queue_rows: [
      {
        queue_item_id: 'RQ-0005',
        effect_type: 'missing_amount_proxy',
        item_type: 'PROXY_REVIEW',
        auto_status: 'AUTO_WATCH',
        target_label: 'Core Module Housing / electricity',
        reason: 'Missing power amount received a company baseline proxy.',
      },
      {
        queue_item_id: 'RQ-0006',
        effect_type: 'electricity_intensity_spike',
        item_type: 'ANOMALY_REVIEW',
        auto_status: 'AUTO_SUSPECTED',
        target_label: 'Bravo Cell Component / electricity',
        reason: 'Electricity intensity exceeds the current company baseline.',
      },
      {
        queue_item_id: 'RQ-0007',
        effect_type: 'unit_error_blocked',
        item_type: 'FIELD_REVIEW',
        auto_status: 'AUTO_BLOCKED',
        target_label: 'Orion Supplier Kit / LNG',
        reason: 'LNG magnitude is not trusted until unit evidence is checked.',
      },
    ],
    emission_point: {
      month: '2026-06',
      month_label: '6월',
      initial_tco2e: 812,
      applied_tco2e: 786,
      delta_tco2e: -26,
      changed_queue_items: 3,
      reasons: [
        {
          queue_item_id: 'RQ-0005',
          label: 'baseline proxy accepted',
          delta_tco2e: -18,
          policy: 'ACCEPT_PROXY',
        },
        {
          queue_item_id: 'RQ-0007',
          label: 'unit error held for evidence',
          delta_tco2e: -8,
          policy: 'REQUEST_EVIDENCE_NO_APPLY',
        },
      ],
    },
  },
  {
    batch_id: 'IB-202607-0043',
    analysis_run_id: 'AR-0003',
    period: '2026-07',
    period_label: '7월',
    scenario_id: 'SCN-monthly-variation',
    random_seed: 43,
    submitted_row_count: 4,
    initial_result_count: 4,
    queue_item_count: 3,
    status: 'ANALYZED',
    queue_rows: [
      {
        queue_item_id: 'RQ-0008',
        effect_type: 'missing_amount_proxy',
        item_type: 'PROXY_REVIEW',
        auto_status: 'AUTO_WATCH',
        target_label: 'Core Module Housing / electricity',
        reason: 'Repeated missing power amount uses a fresh baseline proxy.',
      },
      {
        queue_item_id: 'RQ-0009',
        effect_type: 'electricity_intensity_spike',
        item_type: 'ANOMALY_REVIEW',
        auto_status: 'AUTO_SUSPECTED',
        target_label: 'Bravo Cell Component / electricity',
        reason: 'Spike persists in the next injected month.',
      },
      {
        queue_item_id: 'RQ-0010',
        effect_type: 'unit_error_blocked',
        item_type: 'FIELD_REVIEW',
        auto_status: 'AUTO_BLOCKED',
        target_label: 'Orion Supplier Kit / LNG',
        reason: 'Unit mismatch remains blocked before evidence review.',
      },
    ],
    emission_point: {
      month: '2026-07',
      month_label: '7월',
      initial_tco2e: 846,
      applied_tco2e: 812,
      delta_tco2e: -34,
      changed_queue_items: 3,
      reasons: [
        {
          queue_item_id: 'RQ-0009',
          label: 'persistent spike accepted as review candidate',
          delta_tco2e: -21,
          policy: 'CONFIRMED_ANOMALY_NO_VALUE_CHANGE',
        },
        {
          queue_item_id: 'RQ-0010',
          label: 'unit error held from applied rollup',
          delta_tco2e: -13,
          policy: 'REQUEST_EVIDENCE_NO_APPLY',
        },
      ],
    },
  },
];

const BASE_EMISSION_SERIES: EmissionComparisonPoint[] = [
  {
    month: '2026-01',
    month_label: '1월',
    initial_tco2e: 400,
    applied_tco2e: 400,
    delta_tco2e: 0,
    changed_queue_items: 0,
    reasons: [],
  },
  {
    month: '2026-02',
    month_label: '2월',
    initial_tco2e: 300,
    applied_tco2e: 292,
    delta_tco2e: -8,
    changed_queue_items: 1,
    reasons: [
      {
        queue_item_id: 'RQ-0007',
        label: 'diesel duplicate dismissed',
        delta_tco2e: -8,
        policy: 'DISMISSED_NO_CHANGE',
      },
    ],
  },
  {
    month: '2026-03',
    month_label: '3월',
    initial_tco2e: 550,
    applied_tco2e: 564,
    delta_tco2e: 14,
    changed_queue_items: 1,
    reasons: [
      {
        queue_item_id: 'RQ-0009',
        label: 'steam corrected value applied',
        delta_tco2e: 14,
        policy: 'APPLY_CORRECTED_VALUE',
      },
    ],
  },
  {
    month: '2026-04',
    month_label: '4월',
    initial_tco2e: 480,
    applied_tco2e: 466,
    delta_tco2e: -14,
    changed_queue_items: 2,
    reasons: [
      {
        queue_item_id: 'RQ-0011',
        label: 'site scope correction',
        delta_tco2e: -14,
        policy: 'APPLY_CORRECTED_VALUE',
      },
    ],
  },
  {
    month: '2026-05',
    month_label: '5월',
    initial_tco2e: 700,
    applied_tco2e: 672,
    delta_tco2e: -28,
    changed_queue_items: 3,
    reasons: [
      {
        queue_item_id: 'RQ-0004',
        label: 'proxy accepted from baseline',
        delta_tco2e: -28,
        policy: 'ACCEPT_PROXY',
      },
      {
        queue_item_id: 'RQ-0003',
        label: 'unit error waiting evidence',
        delta_tco2e: 0,
        policy: 'REQUEST_EVIDENCE_NO_APPLY',
      },
    ],
  },
];

export const INITIAL_INJECTION_WORKFLOW_STATE: InjectionWorkflowState = {
  baseline_seed_id: 'BS-anomaly_mvp_v1_seed_1',
  activeBatchIndex: -1,
  currentBatch: null,
  appliedBatches: [],
  availableBatches: DEMO_INJECTION_BATCH_RUNS,
};

function pad4(value: number): string {
  return String(value).padStart(4, '0');
}

function addMonths(startYear: number, startMonth: number, offset: number): string {
  const monthIndex = startMonth - 1 + offset;
  const year = startYear + Math.floor(monthIndex / 12);
  const month = (monthIndex % 12) + 1;
  return `${year}-${String(month).padStart(2, '0')}`;
}

function seededNoise(seed: number, salt: number, amplitude: number): number {
  const raw = Math.sin(seed * 12.9898 + salt * 78.233) * 43758.5453;
  return Math.round(((raw - Math.floor(raw)) - 0.5) * amplitude * 2);
}

type ScenarioEffect = readonly [
  effect_type: string,
  item_type: InjectionReviewQueueRow['item_type'],
  auto_status: InjectionReviewQueueRow['auto_status'],
  target_label: string,
  reason: string,
];

type ScenarioReason = readonly [
  label: string,
  policy: string,
  share: number,
];

interface GeneratedScenario {
  scenario_id: string;
  initial_offset: number;
  delta_base: number;
  effects: readonly ScenarioEffect[];
  reasons: readonly [ScenarioReason, ScenarioReason];
}

const GENERATED_SCENARIOS: readonly GeneratedScenario[] = [
  {
    scenario_id: 'SCN-missing-proxy',
    initial_offset: 12,
    delta_base: -24,
    effects: [
      ['missing_amount_proxy', 'PROXY_REVIEW', 'AUTO_WATCH', 'Core Module Housing / electricity', 'Missing electricity amount receives a company baseline proxy.'],
      ['company_baseline_proxy', 'PROXY_REVIEW', 'AUTO_WATCH', 'Core Module Housing / production', 'Production volume is estimated from company baseline history.'],
      ['proxy_low_confidence', 'FIELD_REVIEW', 'AUTO_BLOCKED', 'Core Module Housing / evidence', 'Proxy confidence is low enough to require evidence review.'],
    ],
    reasons: [
      ['baseline proxy accepted', 'ACCEPT_PROXY', 0.68],
      ['low confidence proxy held', 'REQUEST_EVIDENCE_NO_APPLY', 0.32],
    ],
  },
  {
    scenario_id: 'SCN-intensity-spike',
    initial_offset: 96,
    delta_base: -42,
    effects: [
      ['electricity_intensity_spike', 'ANOMALY_REVIEW', 'AUTO_SUSPECTED', 'Bravo Cell Component / electricity', 'Electricity intensity spikes beyond company baseline.'],
      ['peer_outlier', 'ANOMALY_REVIEW', 'AUTO_SUSPECTED', 'Bravo Cell Component / peer lines', 'Same-site peer lines do not show the same rise.'],
      ['production_energy_decoupling', 'ANOMALY_REVIEW', 'AUTO_SUSPECTED', 'Bravo Cell Component / production', 'Production movement does not explain the energy increase.'],
    ],
    reasons: [
      ['intensity spike marked for review', 'CONFIRMED_ANOMALY_NO_VALUE_CHANGE', 0.54],
      ['peer outlier reduces applied rollup', 'REQUEST_EVIDENCE_NO_APPLY', 0.46],
    ],
  },
  {
    scenario_id: 'SCN-unit-blocked',
    initial_offset: -44,
    delta_base: -18,
    effects: [
      ['unit_error_blocked', 'FIELD_REVIEW', 'AUTO_BLOCKED', 'Orion Supplier Kit / LNG', 'LNG unit magnitude is blocked before evidence review.'],
      ['period_mismatch', 'FIELD_REVIEW', 'AUTO_BLOCKED', 'Orion Supplier Kit / period', 'Source period does not match the reported month.'],
      ['source_conflict', 'FIELD_REVIEW', 'AUTO_BLOCKED', 'Orion Supplier Kit / raw source', 'Raw source rows disagree after normalization.'],
    ],
    reasons: [
      ['unit error held from applied rollup', 'REQUEST_EVIDENCE_NO_APPLY', 0.72],
      ['period mismatch kept open', 'REQUEST_EVIDENCE_NO_APPLY', 0.28],
    ],
  },
  {
    scenario_id: 'SCN-seasonal-recovery',
    initial_offset: -88,
    delta_base: 26,
    effects: [
      ['seasonal_recovery', 'ANOMALY_REVIEW', 'AUTO_WATCH', 'Winter Process Line / electricity', 'Observed movement looks like seasonal recovery after a prior spike.'],
      ['accepted_exception', 'ANOMALY_REVIEW', 'AUTO_WATCH', 'Winter Process Line / operations', 'Known maintenance recovery can explain part of the movement.'],
      ['baseline_band_reentry', 'ANOMALY_REVIEW', 'AUTO_WATCH', 'Winter Process Line / baseline', 'Intensity re-enters the expected baseline band.'],
    ],
    reasons: [
      ['seasonal recovery accepted', 'ACCEPT_EXCEPTION', 0.62],
      ['baseline reentry restores applied value', 'DISMISSED_NO_CHANGE', 0.38],
    ],
  },
  {
    scenario_id: 'SCN-production-energy-decoupling',
    initial_offset: 138,
    delta_base: -58,
    effects: [
      ['production_energy_decoupling', 'ANOMALY_REVIEW', 'AUTO_SUSPECTED', 'High Mix Assembly / electricity', 'Production drops while energy stays elevated.'],
      ['level_shift', 'ANOMALY_REVIEW', 'AUTO_SUSPECTED', 'High Mix Assembly / process', 'A level shift starts after the previous reported month.'],
      ['insufficient_explanation', 'FIELD_REVIEW', 'AUTO_BLOCKED', 'High Mix Assembly / evidence', 'No raw note explains the production and energy split.'],
    ],
    reasons: [
      ['decoupling held for review', 'CONFIRMED_ANOMALY_NO_VALUE_CHANGE', 0.48],
      ['unexplained level shift excluded', 'REQUEST_EVIDENCE_NO_APPLY', 0.52],
    ],
  },
  {
    scenario_id: 'SCN-supplier-proxy-overuse',
    initial_offset: 34,
    delta_base: 14,
    effects: [
      ['supplier_proxy_overuse', 'PROXY_REVIEW', 'AUTO_WATCH', 'Supplier Proxy Group / electricity', 'Supplier relies on proxy values for consecutive months.'],
      ['insufficient_history', 'PROXY_REVIEW', 'AUTO_BLOCKED', 'Supplier Proxy Group / baseline', 'Company-specific history is too thin for strong confidence.'],
      ['peer_based_proxy', 'PROXY_REVIEW', 'AUTO_WATCH', 'Supplier Proxy Group / peer baseline', 'Peer group baseline is used to fill the missing observation.'],
    ],
    reasons: [
      ['peer proxy increases applied rollup', 'ACCEPT_PROXY', 0.7],
      ['thin history remains flagged', 'REQUEST_EVIDENCE_NO_APPLY', 0.3],
    ],
  },
];

function createGeneratedBatch(index: number): InjectionBatchRun {
  const period = addMonths(2026, 6, index);
  const periodMonth = Number(period.slice(5, 7));
  const seed = 42 + index;
  const queueStart = 5 + index * 3;
  const scenario = GENERATED_SCENARIOS[(index - DEMO_INJECTION_BATCH_RUNS.length) % GENERATED_SCENARIOS.length];
  const seasonalWave = Math.round(Math.sin((periodMonth / 12) * Math.PI * 2) * 68);
  const initialTco2e = 760 + index * 21 + scenario.initial_offset + seasonalWave + seededNoise(seed, 1, 52);
  const deltaTco2e = scenario.delta_base + seededNoise(seed, 2, 13);

  return {
    batch_id: `IB-${period.replace('-', '')}-${pad4(seed)}`,
    analysis_run_id: `AR-${pad4(2 + index)}`,
    period,
    period_label: `${periodMonth}월`,
    scenario_id: scenario.scenario_id,
    random_seed: seed,
    submitted_row_count: 4,
    initial_result_count: 4,
    queue_item_count: 3,
    status: 'ANALYZED',
    queue_rows: scenario.effects.map(([effect_type, item_type, auto_status, target_label, reason], rowIndex) => ({
      queue_item_id: `RQ-${pad4(queueStart + rowIndex)}`,
      effect_type,
      item_type,
      auto_status,
      target_label,
      reason: `${reason} (${period})`,
    })),
    emission_point: {
      month: period,
      month_label: `${periodMonth}월`,
      initial_tco2e: initialTco2e,
      applied_tco2e: initialTco2e + deltaTco2e,
      delta_tco2e: deltaTco2e,
      changed_queue_items: 3,
      reasons: [
        {
          queue_item_id: `RQ-${pad4(queueStart)}`,
          label: scenario.reasons[0][0],
          delta_tco2e: Math.round(deltaTco2e * scenario.reasons[0][2]),
          policy: scenario.reasons[0][1],
        },
        {
          queue_item_id: `RQ-${pad4(queueStart + 2)}`,
          label: scenario.reasons[1][0],
          delta_tco2e: deltaTco2e - Math.round(deltaTco2e * scenario.reasons[0][2]),
          policy: scenario.reasons[1][1],
        },
      ],
    },
  };
}

function getInjectionBatch(index: number): InjectionBatchRun {
  return DEMO_INJECTION_BATCH_RUNS[index] ?? createGeneratedBatch(index);
}

function getBatchIndex(batch: InjectionBatchRun): number {
  return batch.random_seed - 42;
}

function confidenceForStatus(status: InjectionReviewQueueRow['auto_status']): number {
  if (status === 'AUTO_SUSPECTED') return 0.91;
  if (status === 'AUTO_WATCH') return 0.68;
  return 0.34;
}

function reviewDecisionForRow(row: InjectionReviewQueueRow): string {
  if (row.item_type === 'ANOMALY_REVIEW') return 'numeric_outlier';
  if (row.auto_status === 'AUTO_BLOCKED') return 'evidence_required';
  if (row.item_type === 'PROXY_REVIEW') return 'evidence_required';
  return 'ambiguous_candidates';
}

function adminActionForRow(row: InjectionReviewQueueRow): string {
  if (row.item_type === 'ANOMALY_REVIEW') return 'review_numeric_outlier';
  if (row.auto_status === 'AUTO_BLOCKED') return 'request_evidence';
  if (row.item_type === 'PROXY_REVIEW') return 'direct_confirm';
  return 'direct_confirm';
}

function subIdFromQueueItemId(queueItemId: string): number {
  const digits = queueItemId.replace(/\D/g, '');
  return digits ? Number(digits) : 0;
}

function activityTypeFromTarget(targetLabel: string): string {
  const normalized = targetLabel.toLowerCase();
  if (normalized.includes('lng') || normalized.includes('gas')) return 'natural_gas';
  if (normalized.includes('steam')) return 'steam';
  if (normalized.includes('diesel')) return 'diesel';
  return 'electricity';
}

function previousPeriod(period: string): string {
  const year = Number(period.slice(0, 4));
  const month = Number(period.slice(5, 7));
  return addMonths(year, month, -1);
}

function severityForRow(row: InjectionReviewQueueRow): string {
  if (row.auto_status === 'AUTO_BLOCKED' || row.auto_status === 'AUTO_SUSPECTED') return 'HIGH';
  return 'MEDIUM';
}

function buildReviewCandidate(row: InjectionReviewQueueRow, batch: InjectionBatchRun): ReviewCandidate {
  const candidate: ReviewCandidate = {
    metric: row.effect_type,
    message: `${row.reason} batch=${batch.batch_id} analysis=${batch.analysis_run_id}`,
    observed: batch.emission_point.initial_tco2e,
    baseline: batch.emission_point.applied_tco2e,
    normalized: batch.emission_point.delta_tco2e,
  };

  return candidate;
}

function reviewOutcomeForAction(action: InjectedReviewAction) {
  if (action === 'ACCEPT_PROXY') {
    return {
      review_status: 'ACCEPTED_EXCEPTION',
      resolution_status: 'RESOLVED',
      applied_policy: 'ACCEPT_PROXY',
    };
  }

  if (action === 'CONFIRM') {
    return {
      review_status: 'HUMAN_CONFIRMED',
      resolution_status: 'RESOLVED',
      applied_policy: 'CONFIRMED_ANOMALY_NO_VALUE_CHANGE',
    };
  }

  if (action === 'DISMISS') {
    return {
      review_status: 'HUMAN_DISMISSED',
      resolution_status: 'RESOLVED',
      applied_policy: 'DISMISSED_NO_CHANGE',
    };
  }

  if (action === 'ACCEPT_EXCEPTION') {
    return {
      review_status: 'ACCEPTED_EXCEPTION',
      resolution_status: 'RESOLVED',
      applied_policy: 'ACCEPT_EXCEPTION',
    };
  }

  return {
    review_status: 'NEEDS_EVIDENCE',
    resolution_status: 'RFI_PENDING',
    applied_policy: 'REQUEST_EVIDENCE_NO_APPLY',
  };
}

function findInjectedQueueRow(state: InjectionWorkflowState, queueItemId: string) {
  for (const batch of state.appliedBatches) {
    const row = batch.queue_rows.find((item) => item.queue_item_id === queueItemId);
    if (row) {
      return { batch, row };
    }
  }

  return undefined;
}

function toInjectedReviewQueueItem(
  batch: InjectionBatchRun,
  row: InjectionReviewQueueRow,
): ReviewQueueViewItem {
  return {
    item_key: row.queue_item_id,
    source_queue_item_id: row.queue_item_id,
    source_analysis_run_id: batch.analysis_run_id,
    source_batch_id: batch.batch_id,
    source_item_type: row.item_type,
    sub_id: subIdFromQueueItemId(row.queue_item_id),
    field_path: `analysis.${batch.analysis_run_id}.${row.queue_item_id}.${row.effect_type}`,
    field_label: row.item_type,
    raw_value: row.target_label,
    normalized_value: row.reason,
    engine: 'analysis_run_projection',
    decision: reviewDecisionForRow(row),
    candidate_json: [buildReviewCandidate(row, batch)],
    confidence: confidenceForStatus(row.auto_status),
    ai_status: 'not_run',
    admin_action: adminActionForRow(row),
    status: {},
    runtime_ref: {
      synthetic_bundle_id: batch.batch_id,
      analysis_run_id: batch.analysis_run_id,
      queue_item_id: row.queue_item_id,
    },
    created_at: `${batch.period}-28T00:00:00`,
  };
}

function appliedDeltaForEvent(batch: InjectionBatchRun, event: InjectionReviewEvent): number | undefined {
  if (event.resolution_status !== 'RESOLVED') return undefined;

  const existingReason = batch.emission_point.reasons.find(
    (reason) => reason.queue_item_id === event.queue_item_id,
  );

  if (
    event.applied_policy === 'DISMISSED_NO_CHANGE' ||
    event.applied_policy === 'CONFIRMED_ANOMALY_NO_VALUE_CHANGE'
  ) {
    return existingReason?.delta_tco2e ?? 0;
  }

  if (event.applied_policy === 'ACCEPT_PROXY' || event.applied_policy === 'ACCEPT_EXCEPTION') {
    return existingReason?.delta_tco2e ?? 0;
  }

  return existingReason?.delta_tco2e ?? 0;
}

function appliedReasonForEvent(
  batch: InjectionBatchRun,
  event: InjectionReviewEvent,
): EmissionDeltaReason | undefined {
  const delta = appliedDeltaForEvent(batch, event);
  if (delta === undefined) return undefined;

  const existingReason = batch.emission_point.reasons.find(
    (reason) => reason.queue_item_id === event.queue_item_id,
  );

  return {
    queue_item_id: event.queue_item_id,
    label: existingReason?.label ?? event.review_status.toLowerCase(),
    delta_tco2e: delta,
    policy: event.applied_policy,
  };
}

function toInjectedAppliedResult(
  batch: InjectionBatchRun,
  event: InjectionReviewEvent,
): InjectionAppliedResult | undefined {
  const reason = appliedReasonForEvent(batch, event);
  if (!reason) return undefined;

  return {
    applied_id: `APP-${event.queue_item_id}`,
    queue_item_id: event.queue_item_id,
    analysis_run_id: event.analysis_run_id,
    batch_id: event.batch_id,
    applied_value: String(batch.emission_point.initial_tco2e + reason.delta_tco2e),
    applied_unit: 'tCO2e',
    applied_policy: event.applied_policy,
    applied_at: event.created_at,
  };
}

function differenceTypeForComparison(
  event: InjectionReviewEvent | undefined,
  appliedResult: InjectionAppliedResult | undefined,
  initialValue: string,
) {
  if (!event) return 'NOT_APPLIED';
  if (event.resolution_status === 'RFI_PENDING') return 'UNRESOLVED';
  if (!appliedResult) return 'NOT_APPLIED';
  if (appliedResult.applied_value !== initialValue) return 'CORRECTED_VALUE';
  return 'NO_VALUE_CHANGE';
}

function differenceSummaryForComparison(
  event: InjectionReviewEvent | undefined,
  appliedResult: InjectionAppliedResult | undefined,
  row: InjectionReviewQueueRow,
) {
  if (!event) return `${row.item_type} is waiting for human review.`;
  if (event.resolution_status === 'RFI_PENDING') return `${row.effect_type} is waiting for evidence before apply.`;
  if (!appliedResult) return `${row.effect_type} has no applied result.`;
  return `review applied ${event.applied_policy} to ${row.effect_type}.`;
}

function initialResultIdForQueueItem(queueItemId: string) {
  return `IAR-${queueItemId.replace(/^RQ-/, '')}`;
}

function targetTypeForRow(row: InjectionReviewQueueRow) {
  return row.item_type === 'ANOMALY_REVIEW' ? 'monthly_observation' : 'field_value';
}

function toInjectedAnalysisComparison(
  batch: InjectionBatchRun,
  row: InjectionReviewQueueRow,
  event: InjectionReviewEvent | undefined,
): AnalysisComparison {
  const appliedResult = event ? toInjectedAppliedResult(batch, event) : undefined;
  const initialValue = String(batch.emission_point.initial_tco2e);

  return {
    queue_item_id: row.queue_item_id,
    analysis_run_id: batch.analysis_run_id,
    initial_result_id: initialResultIdForQueueItem(row.queue_item_id),
    target_type: targetTypeForRow(row),
    target_id: `${batch.batch_id}.${row.effect_type}`,
    item_type: row.item_type,
    raw_value: row.target_label,
    initial_value: initialValue,
    initial_policy: row.auto_status,
    final_value: appliedResult?.applied_value ?? '',
    applied_policy: event?.applied_policy ?? '',
    review_status: event?.review_status ?? 'UNREVIEWED',
    resolution_status: event?.resolution_status ?? 'OPEN',
    difference_type: differenceTypeForComparison(event, appliedResult, initialValue),
    difference_summary: differenceSummaryForComparison(event, appliedResult, row),
  };
}

function applyReviewEventsToEmissionPoint(
  batch: InjectionBatchRun,
  reviewEventsByQueueItemId: InjectionReviewEventMap,
): EmissionComparisonPoint {
  const reasons = batch.queue_rows
    .map((row) => reviewEventsByQueueItemId[row.queue_item_id])
    .filter((event): event is InjectionReviewEvent => Boolean(event))
    .map((event) => appliedReasonForEvent(batch, event))
    .filter((reason): reason is EmissionDeltaReason => Boolean(reason));
  const deltaTco2e = reasons.reduce((total, reason) => total + reason.delta_tco2e, 0);

  return {
    ...batch.emission_point,
    applied_tco2e: batch.emission_point.initial_tco2e + deltaTco2e,
    delta_tco2e: deltaTco2e,
    changed_queue_items: reasons.length,
    reasons,
  };
}

function toInjectedAnomalyCandidate(
  batch: InjectionBatchRun,
  row: InjectionReviewQueueRow,
): AnomalyCandidate {
  const numericId = String(subIdFromQueueItemId(row.queue_item_id)).padStart(4, '0');
  const activityType = activityTypeFromTarget(row.target_label);
  const baselineValue = batch.emission_point.applied_tco2e;
  const observedValue = batch.emission_point.initial_tco2e;
  const deltaPct =
    baselineValue === 0
      ? 0
      : Number((((observedValue - baselineValue) / Math.abs(baselineValue)) * 100).toFixed(1));

  return {
    candidate_id: `AC-${row.queue_item_id}`,
    company_id: `C-INJ-${batch.random_seed}`,
    site_id: `SITE-${batch.period.replace('-', '')}`,
    line_id: `LINE-${numericId}`,
    meter_id: `MTR-${numericId}-${activityType.toUpperCase()}`,
    product_id: `PRD-${batch.random_seed}`,
    activity_type: activityType,
    period_start: batch.period,
    period_end: batch.period,
    metric: row.effect_type,
    auto_status: row.auto_status,
    score: confidenceForStatus(row.auto_status),
    severity: severityForRow(row),
    reason_code: row.effect_type,
    baseline_value: baselineValue,
    observed_value: observedValue,
    delta_pct: deltaPct,
    baseline_window_start: '2024-01',
    baseline_window_end: previousPeriod(batch.period),
    created_at: `${batch.period}-28T00:00:00`,
  };
}

export function advanceInjectionWorkflow(
  state: InjectionWorkflowState,
): InjectionWorkflowState {
  const nextIndex = state.activeBatchIndex + 1;
  const nextBatch = getInjectionBatch(nextIndex);

  return {
    ...state,
    activeBatchIndex: nextIndex,
    currentBatch: nextBatch,
    appliedBatches: [...state.appliedBatches, nextBatch],
  };
}

export function resetInjectionWorkflow(
  state: InjectionWorkflowState = INITIAL_INJECTION_WORKFLOW_STATE,
): InjectionWorkflowState {
  return {
    baseline_seed_id: state.baseline_seed_id,
    activeBatchIndex: -1,
    currentBatch: null,
    appliedBatches: [],
    availableBatches: state.availableBatches,
  };
}

export function keepLatestInjectionBatches(
  state: InjectionWorkflowState,
  keepCount: number,
): InjectionWorkflowState {
  const normalizedKeepCount = Math.max(0, Math.floor(keepCount));

  if (normalizedKeepCount === 0) {
    return resetInjectionWorkflow(state);
  }

  const appliedBatches = state.appliedBatches.slice(-normalizedKeepCount);
  const currentBatch = appliedBatches.at(-1) ?? null;

  return {
    ...state,
    activeBatchIndex: currentBatch ? getBatchIndex(currentBatch) : -1,
    currentBatch,
    appliedBatches,
  };
}

export function buildInjectionWorkflowSummary(
  state: InjectionWorkflowState,
): InjectionWorkflowSummary {
  const appliedBatches = state.appliedBatches;

  return {
    seedLabel: state.baseline_seed_id,
    batchLabel: state.currentBatch?.batch_id ?? 'No injected batch',
    analysisRunLabel: state.currentBatch?.analysis_run_id ?? 'Not analyzed',
    injectedBatchCount: appliedBatches.length,
    submittedRowCount: appliedBatches.reduce((total, batch) => total + batch.submitted_row_count, 0),
    initialResultCount: appliedBatches.reduce((total, batch) => total + batch.initial_result_count, 0),
    queueItemCount: appliedBatches.reduce((total, batch) => total + batch.queue_item_count, 0),
  };
}

export function buildInjectionReviewQueueRows(
  state: InjectionWorkflowState,
): InjectionReviewQueueRow[] {
  return state.appliedBatches.flatMap((batch) => batch.queue_rows);
}

export function buildInjectedReviewQueueItems(
  state: InjectionWorkflowState,
): ReviewQueueViewItem[] {
  return state.appliedBatches.flatMap((batch) =>
    batch.queue_rows.map((row) => toInjectedReviewQueueItem(batch, row)),
  );
}

export function buildInjectedReviewEvent(
  state: InjectionWorkflowState,
  queueItemId: string,
  action: InjectedReviewAction,
  sequence = 1,
): InjectionReviewEvent {
  const match = findInjectedQueueRow(state, queueItemId);
  if (!match) {
    throw new Error(`Unknown injected queue item: ${queueItemId}`);
  }

  const outcome = reviewOutcomeForAction(action);

  return {
    review_event_id: `REV-${String(sequence).padStart(4, '0')}-${queueItemId}-${action}`,
    sequence,
    queue_item_id: queueItemId,
    analysis_run_id: match.batch.analysis_run_id,
    batch_id: match.batch.batch_id,
    action,
    ...outcome,
    created_at: `${match.batch.period}-28T00:00:00`,
  };
}

export function appendInjectedReviewEvent(
  state: InjectionWorkflowState,
  events: InjectionReviewEvent[],
  queueItemId: string,
  action: InjectedReviewAction,
): InjectionReviewEvent[] {
  return [
    ...events,
    buildInjectedReviewEvent(state, queueItemId, action, events.length + 1),
  ];
}

export function buildLatestInjectedReviewEventMap(
  events: InjectionReviewEvent[],
): InjectionReviewEventMap {
  return events.reduce<InjectionReviewEventMap>((latestByQueueItemId, event) => {
    latestByQueueItemId[event.queue_item_id] = event;
    return latestByQueueItemId;
  }, {});
}

export function filterInjectedReviewEvents(
  state: InjectionWorkflowState,
  events: InjectionReviewEvent[],
): InjectionReviewEvent[] {
  const currentQueueItemIds = new Set(buildInjectionReviewQueueRows(state).map((row) => row.queue_item_id));
  return events.filter((event) => currentQueueItemIds.has(event.queue_item_id));
}

export function buildInjectedAppliedResults(
  state: InjectionWorkflowState,
  reviewEventsByQueueItemId: InjectionReviewEventMap,
): InjectionAppliedResult[] {
  return state.appliedBatches.flatMap((batch) =>
    batch.queue_rows
      .map((row) => reviewEventsByQueueItemId[row.queue_item_id])
      .filter((event): event is InjectionReviewEvent => Boolean(event))
      .map((event) => toInjectedAppliedResult(batch, event))
      .filter((result): result is InjectionAppliedResult => Boolean(result)),
  );
}

export function buildInjectedAnalysisComparisons(
  state: InjectionWorkflowState,
  reviewEventsByQueueItemId: InjectionReviewEventMap,
): AnalysisComparison[] {
  return state.appliedBatches.flatMap((batch) =>
    batch.queue_rows.map((row) =>
      toInjectedAnalysisComparison(batch, row, reviewEventsByQueueItemId[row.queue_item_id]),
    ),
  );
}

export function buildInjectedAnomalyCandidates(
  state: InjectionWorkflowState,
): AnomalyCandidate[] {
  return state.appliedBatches.flatMap((batch) =>
    batch.queue_rows
      .filter((row) => row.item_type === 'ANOMALY_REVIEW')
      .map((row) => toInjectedAnomalyCandidate(batch, row)),
  );
}

export function buildInjectionEmissionSeries(
  state: InjectionWorkflowState,
  reviewEventsByQueueItemId?: InjectionReviewEventMap,
): EmissionComparisonPoint[] {
  if (state.appliedBatches.length === 0) return BASE_EMISSION_SERIES;

  return [
    ...BASE_EMISSION_SERIES,
    ...state.appliedBatches.map((batch) =>
      reviewEventsByQueueItemId === undefined
        ? batch.emission_point
        : applyReviewEventsToEmissionPoint(batch, reviewEventsByQueueItemId),
    ),
  ];
}
