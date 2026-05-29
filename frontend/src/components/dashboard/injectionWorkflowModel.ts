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

export function buildInjectionEmissionSeries(
  state: InjectionWorkflowState,
): EmissionComparisonPoint[] {
  if (state.appliedBatches.length === 0) return BASE_EMISSION_SERIES;

  return [
    ...BASE_EMISSION_SERIES,
    ...state.appliedBatches.map((batch) => batch.emission_point),
  ];
}
