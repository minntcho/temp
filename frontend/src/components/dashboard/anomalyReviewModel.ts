export interface AnomalyCandidate {
  candidate_id: string;
  company_id: string;
  site_id: string;
  line_id: string;
  meter_id: string;
  product_id: string;
  activity_type: string;
  period_start: string;
  period_end: string;
  metric: string;
  auto_status: string;
  score: string | number;
  severity: string;
  reason_code: string;
  baseline_value: string | number;
  observed_value: string | number;
  delta_pct: string | number;
  baseline_window_start: string;
  baseline_window_end: string;
  created_at: string;
}

export interface AnomalyCandidateResolution {
  items: AnomalyCandidate[];
  source: 'api' | 'demo' | 'empty';
}

export interface AnomalyEvidenceEvent {
  anomaly_event_id?: string;
  anomaly_type?: string;
  root_cause?: string;
  severity?: string;
  direction?: string;
  [key: string]: string | number | boolean | undefined;
}

export interface AnomalyBaselinePoint {
  period: string;
  baseline_amount?: string | number;
  baseline_intensity?: string | number;
  baseline_production?: string | number;
  baseline_co2e_kg?: string | number;
  [key: string]: string | number | boolean | undefined;
}

export interface AnomalyObservedPoint {
  observation_id?: string;
  period: string;
  observed_amount?: string | number;
  observed_intensity?: string | number;
  production_volume?: string | number;
  observed_co2e_kg?: string | number;
  is_anomaly?: string | boolean;
  [key: string]: string | number | boolean | undefined;
}

export interface AnomalySourceRow {
  observation_id?: string;
  source_type?: string;
  source_ref?: string;
  source_row_id?: string;
  field_path?: string;
  [key: string]: string | number | boolean | undefined;
}

export interface AnomalyCandidateEvidence {
  candidate: AnomalyCandidate;
  event?: AnomalyEvidenceEvent;
  baseline_series: AnomalyBaselinePoint[];
  observed_series: AnomalyObservedPoint[];
  source_rows: AnomalySourceRow[];
}

export interface AnomalyEvidenceResolution {
  evidence: AnomalyCandidateEvidence;
  source: 'api' | 'demo';
}

export interface EvidenceTrendRow {
  period: string;
  baselineAmount?: number;
  observedAmount?: number;
  baselineIntensity?: number;
  observedIntensity?: number;
  isCandidatePeriod: boolean;
  isAnomaly: boolean;
}

export interface AnomalyQueueSummary {
  total: number;
  suspected: number;
  blocked: number;
  highSeverity: number;
  needsEvidence: number;
}

export const DEMO_ANOMALY_CANDIDATES: AnomalyCandidate[] = [
  {
    candidate_id: 'AC-0001',
    company_id: 'C-9102',
    site_id: 'SITE-9102',
    line_id: 'LINE-9102-001',
    meter_id: 'MTR-9102-ELECTRICITY-001',
    product_id: 'PRD-9102',
    activity_type: 'electricity',
    period_start: '2026-05',
    period_end: '2026-05',
    metric: 'electricity_intensity',
    auto_status: 'AUTO_SUSPECTED',
    score: 0.91,
    severity: 'HIGH',
    reason_code: 'intensity_spike',
    baseline_value: 2.4,
    observed_value: 4.0625,
    delta_pct: 69.271,
    baseline_window_start: '2024-01',
    baseline_window_end: '2026-04',
    created_at: '2026-05-29T10:00:00',
  },
  {
    candidate_id: 'AC-0002',
    company_id: 'C-9106',
    site_id: 'SITE-9106',
    line_id: 'LINE-9106-001',
    meter_id: 'MTR-9106-STEAM-001',
    product_id: 'PRD-9106',
    activity_type: 'steam',
    period_start: '2026-03',
    period_end: '2026-05',
    metric: 'steam_intensity',
    auto_status: 'AUTO_SUSPECTED',
    score: 0.74,
    severity: 'MEDIUM',
    reason_code: 'gradual_drift',
    baseline_value: 0.008424,
    observed_value: 0.012973,
    delta_pct: 54.0,
    baseline_window_start: '2024-01',
    baseline_window_end: '2026-04',
    created_at: '2026-05-29T10:00:00',
  },
  {
    candidate_id: 'AC-0003',
    company_id: 'C-9115',
    site_id: 'SITE-9115',
    line_id: 'LINE-9115-001',
    meter_id: 'MTR-9115-NATURAL_GAS-001',
    product_id: 'PRD-9115',
    activity_type: 'natural_gas',
    period_start: '2026-05',
    period_end: '2026-05',
    metric: 'data_quality',
    auto_status: 'AUTO_BLOCKED',
    score: 0.91,
    severity: 'HIGH',
    reason_code: 'unit_error',
    baseline_value: 0.0648,
    observed_value: 486172.0,
    delta_pct: 750265332.099,
    baseline_window_start: '2024-01',
    baseline_window_end: '2026-04',
    created_at: '2026-05-29T10:00:00',
  },
];

export const DEMO_ANOMALY_EVIDENCE: Record<string, AnomalyCandidateEvidence> = {
  'AC-0001': buildDemoEvidence(DEMO_ANOMALY_CANDIDATES[0], [
    ['2026-01', 2.36, 2.31, false],
    ['2026-02', 2.42, 2.39, false],
    ['2026-03', 2.38, 2.44, false],
    ['2026-04', 2.41, 2.52, false],
    ['2026-05', 2.4, 4.0625, true],
  ]),
  'AC-0002': buildDemoEvidence(DEMO_ANOMALY_CANDIDATES[1], [
    ['2026-01', 0.0083, 0.0081, false],
    ['2026-02', 0.0085, 0.0088, false],
    ['2026-03', 0.0084, 0.0101, true],
    ['2026-04', 0.0086, 0.0115, true],
    ['2026-05', 0.008424, 0.012973, true],
  ]),
  'AC-0003': buildDemoEvidence(DEMO_ANOMALY_CANDIDATES[2], [
    ['2026-01', 0.064, 0.063, false],
    ['2026-02', 0.066, 0.065, false],
    ['2026-03', 0.065, 0.066, false],
    ['2026-04', 0.0648, 0.0651, false],
    ['2026-05', 0.0648, 486172.0, true],
  ]),
};

export function resolveAnomalyCandidates({
  apiItems,
  isError,
  showInspectionData,
}: {
  apiItems?: AnomalyCandidate[];
  isError: boolean;
  showInspectionData: boolean;
}): AnomalyCandidateResolution {
  if (apiItems && apiItems.length > 0) {
    return { items: apiItems, source: 'api' };
  }

  if (isError || showInspectionData) {
    return { items: DEMO_ANOMALY_CANDIDATES, source: 'demo' };
  }

  return { items: [], source: 'empty' };
}

export function resolveAnomalyEvidence({
  apiEvidence,
  candidate,
  isError,
  showInspectionData,
}: {
  apiEvidence?: AnomalyCandidateEvidence;
  candidate?: AnomalyCandidate;
  isError: boolean;
  showInspectionData: boolean;
}): AnomalyEvidenceResolution {
  if (apiEvidence && hasEvidenceSeries(apiEvidence)) {
    return { evidence: apiEvidence, source: 'api' };
  }

  const fallbackCandidate = candidate || DEMO_ANOMALY_CANDIDATES[0];
  const evidence =
    DEMO_ANOMALY_EVIDENCE[fallbackCandidate.candidate_id] ||
    buildFallbackEvidence(fallbackCandidate, isError || showInspectionData);

  return { evidence, source: 'demo' };
}

export function buildAnomalyQueueSummary(items: AnomalyCandidate[]): AnomalyQueueSummary {
  return {
    total: items.length,
    suspected: items.filter((item) => item.auto_status === 'AUTO_SUSPECTED').length,
    blocked: items.filter((item) => item.auto_status === 'AUTO_BLOCKED').length,
    highSeverity: items.filter((item) => item.severity === 'HIGH').length,
    needsEvidence: items.filter((item) => item.auto_status === 'AUTO_BLOCKED').length,
  };
}

export function buildEvidenceTrendRows(evidence: AnomalyCandidateEvidence): EvidenceTrendRow[] {
  const rowsByPeriod = new Map<string, EvidenceTrendRow>();

  evidence.baseline_series.forEach((point) => {
    const row = rowsByPeriod.get(point.period) || buildEmptyTrendRow(evidence.candidate, point.period);
    row.baselineAmount = parseNumber(point.baseline_amount);
    row.baselineIntensity = parseNumber(point.baseline_intensity);
    rowsByPeriod.set(point.period, row);
  });

  evidence.observed_series.forEach((point) => {
    const row = rowsByPeriod.get(point.period) || buildEmptyTrendRow(evidence.candidate, point.period);
    row.observedAmount = parseNumber(point.observed_amount);
    row.observedIntensity = parseNumber(point.observed_intensity);
    row.isAnomaly = point.is_anomaly === true || point.is_anomaly === 'true' || row.isCandidatePeriod;
    rowsByPeriod.set(point.period, row);
  });

  return Array.from(rowsByPeriod.values()).sort((a, b) => a.period.localeCompare(b.period));
}

export function autoStatusLabel(status: string) {
  const labels: Record<string, string> = {
    AUTO_CLEAR: '정상',
    AUTO_WATCH: '관찰',
    AUTO_SUSPECTED: '검토 필요',
    AUTO_BLOCKED: '계산 차단',
  };
  return labels[status] || status;
}

export function reasonCodeLabel(reasonCode: string) {
  const labels: Record<string, string> = {
    missing_amount: '값 누락',
    unit_error: '단위 오류',
    period_mismatch: '기간 불일치',
    insufficient_history: '이력 부족',
    point_spike: '단일 급등',
    gradual_drift: '점진 드리프트',
    level_shift: '수준 변화',
    intensity_spike: '강도 급등',
    peer_outlier: 'Peer 이상',
    production_energy_decoupling: '생산량-에너지 괴리',
    seasonal_break: '계절성 이탈',
  };
  return labels[reasonCode] || reasonCode;
}

export function activityLabel(activityType: string) {
  const labels: Record<string, string> = {
    electricity: '전력',
    natural_gas: 'LNG',
    steam: '스팀',
    diesel: '디젤',
  };
  return labels[activityType] || activityType;
}

export function formatAnomalyScore(score: string | number) {
  const value = Number(score);
  if (Number.isNaN(value)) {
    return '-';
  }
  return `${Math.round(value * 100)}%`;
}

export function formatDelta(delta: string | number) {
  const value = Number(delta);
  if (Number.isNaN(value)) {
    return '-';
  }
  return `${value > 0 ? '+' : ''}${value.toFixed(1)}%`;
}

export function formatCandidatePeriod(item: AnomalyCandidate) {
  if (item.period_start === item.period_end) {
    return item.period_start;
  }
  return `${item.period_start} ~ ${item.period_end}`;
}

export function formatEvidenceNumber(value?: number) {
  if (value === undefined || Number.isNaN(value)) {
    return '-';
  }
  if (Math.abs(value) >= 1000) {
    return value.toLocaleString(undefined, { maximumFractionDigits: 0 });
  }
  if (Math.abs(value) < 0.1) {
    return value.toFixed(4);
  }
  return value.toFixed(2);
}

function hasEvidenceSeries(evidence: AnomalyCandidateEvidence) {
  return evidence.baseline_series.length > 0 || evidence.observed_series.length > 0;
}

function buildEmptyTrendRow(candidate: AnomalyCandidate, period: string): EvidenceTrendRow {
  return {
    period,
    isCandidatePeriod: candidate.period_start <= period && period <= candidate.period_end,
    isAnomaly: false,
  };
}

function parseNumber(value: string | number | boolean | undefined) {
  if (value === undefined || typeof value === 'boolean') {
    return undefined;
  }
  const parsed = Number(value);
  return Number.isNaN(parsed) ? undefined : parsed;
}

function buildDemoEvidence(
  candidate: AnomalyCandidate,
  points: Array<[period: string, baselineIntensity: number, observedIntensity: number, isAnomaly: boolean]>,
): AnomalyCandidateEvidence {
  return {
    candidate,
    event: {
      anomaly_event_id: candidate.candidate_id.replace('AC', 'AE'),
      anomaly_type: candidate.reason_code,
      root_cause: candidate.reason_code === 'unit_error' ? 'unit_mapping_error' : 'synthetic_review_seed',
      severity: candidate.severity,
    },
    baseline_series: points.map(([period, baselineIntensity]) => ({
      period,
      baseline_amount: baselineIntensity * 100,
      baseline_intensity: baselineIntensity,
      baseline_production: 100,
    })),
    observed_series: points.map(([period, , observedIntensity, isAnomaly]) => ({
      observation_id: `OBS-${candidate.candidate_id}-${period}`,
      period,
      observed_amount: observedIntensity * 100,
      observed_intensity: observedIntensity,
      production_volume: 100,
      is_anomaly: isAnomaly ? 'true' : 'false',
    })),
    source_rows: points.map(([period]) => ({
      observation_id: `OBS-${candidate.candidate_id}-${period}`,
      source_type: 'demo_evidence',
      source_ref: `demo_${candidate.candidate_id}_${period}.csv`,
      field_path: 'evaluation.monthly_observed.observed_intensity',
    })),
  };
}

function buildFallbackEvidence(candidate: AnomalyCandidate, includeSyntheticSource: boolean): AnomalyCandidateEvidence {
  const baseline = Number(candidate.baseline_value);
  const observed = Number(candidate.observed_value);
  const periods =
    candidate.period_start === candidate.period_end
      ? [candidate.baseline_window_end, candidate.period_end]
      : [candidate.period_start, candidate.period_end];

  return {
    candidate,
    event: {
      anomaly_type: candidate.reason_code,
      severity: candidate.severity,
    },
    baseline_series: periods.map((period) => ({
      period,
      baseline_amount: baseline,
      baseline_intensity: baseline,
    })),
    observed_series: periods.map((period) => ({
      observation_id: `OBS-${candidate.candidate_id}-${period}`,
      period,
      observed_amount: period === candidate.period_end ? observed : baseline,
      observed_intensity: period === candidate.period_end ? observed : baseline,
      is_anomaly: period === candidate.period_end ? 'true' : 'false',
    })),
    source_rows: includeSyntheticSource
      ? [
          {
            observation_id: `OBS-${candidate.candidate_id}-${candidate.period_end}`,
            source_type: 'fallback_evidence',
            source_ref: 'candidate_values',
            field_path: 'anomaly_candidates.observed_value',
          },
        ]
      : [],
  };
}
