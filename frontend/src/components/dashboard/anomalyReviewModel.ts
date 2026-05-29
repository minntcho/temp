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

export function buildAnomalyQueueSummary(items: AnomalyCandidate[]): AnomalyQueueSummary {
  return {
    total: items.length,
    suspected: items.filter((item) => item.auto_status === 'AUTO_SUSPECTED').length,
    blocked: items.filter((item) => item.auto_status === 'AUTO_BLOCKED').length,
    highSeverity: items.filter((item) => item.severity === 'HIGH').length,
    needsEvidence: items.filter((item) => item.auto_status === 'AUTO_BLOCKED').length,
  };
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
