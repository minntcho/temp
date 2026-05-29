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

export interface EmissionComparisonSummary {
  latestMonth: string;
  latestInitial: number;
  latestApplied: number;
  latestDelta: number;
  totalAbsDelta: number;
  changedQueueItemCount: number;
}

export interface EmissionDeltaReasonRow extends EmissionDeltaReason {
  month: string;
  month_label: string;
}

export const DEMO_EMISSION_COMPARISON_SERIES: EmissionComparisonPoint[] = [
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
  {
    month: '2026-06',
    month_label: '6월',
    initial_tco2e: 620,
    applied_tco2e: 598,
    delta_tco2e: -22,
    changed_queue_items: 1,
    reasons: [
      {
        queue_item_id: 'RQ-0015',
        label: 'electricity meter backfill accepted',
        delta_tco2e: -22,
        policy: 'ACCEPT_EXCEPTION',
      },
    ],
  },
];

export function buildEmissionComparisonSummary(
  series: EmissionComparisonPoint[],
): EmissionComparisonSummary {
  const latest = series[series.length - 1];

  return {
    latestMonth: latest?.month ?? '',
    latestInitial: latest?.initial_tco2e ?? 0,
    latestApplied: latest?.applied_tco2e ?? 0,
    latestDelta: latest?.delta_tco2e ?? 0,
    totalAbsDelta: series.reduce((sum, point) => sum + Math.abs(point.delta_tco2e), 0),
    changedQueueItemCount: series.reduce((sum, point) => sum + point.changed_queue_items, 0),
  };
}

export function buildEmissionDeltaReasons(
  series: EmissionComparisonPoint[],
): EmissionDeltaReasonRow[] {
  return series
    .flatMap((point) =>
      point.reasons.map((reason) => ({
        ...reason,
        month: point.month,
        month_label: point.month_label,
      })),
    )
    .filter((reason) => reason.delta_tco2e !== 0)
    .sort((left, right) => Math.abs(right.delta_tco2e) - Math.abs(left.delta_tco2e))
    .slice(0, 3);
}

export function formatSignedTco2e(value: number) {
  if (value === 0) return '0 tCO2e';
  return `${value > 0 ? '+' : ''}${value} tCO2e`;
}
