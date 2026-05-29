'use client';

import React, { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Gauge,
  LineChart,
  Search,
  ShieldAlert,
} from 'lucide-react';
import apiClient from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { useToast } from '@/hooks/use-toast';
import {
  AnomalyCandidate,
  activityLabel,
  autoStatusLabel,
  buildAnomalyQueueSummary,
  formatAnomalyScore,
  formatCandidatePeriod,
  formatDelta,
  reasonCodeLabel,
  resolveAnomalyCandidates,
} from './anomalyReviewModel';

interface AnomalyReviewQueuePanelProps {
  showInspectionData?: boolean;
}

const STATUS_META: Record<string, { className: string; icon: React.ElementType }> = {
  AUTO_CLEAR: {
    className: 'border-emerald-100 bg-emerald-50 text-emerald-700',
    icon: CheckCircle2,
  },
  AUTO_WATCH: {
    className: 'border-blue-100 bg-blue-50 text-blue-700',
    icon: Search,
  },
  AUTO_SUSPECTED: {
    className: 'border-amber-100 bg-amber-50 text-amber-700',
    icon: ShieldAlert,
  },
  AUTO_BLOCKED: {
    className: 'border-red-100 bg-red-50 text-red-700',
    icon: Ban,
  },
};

export default function AnomalyReviewQueuePanel({
  showInspectionData = false,
}: AnomalyReviewQueuePanelProps) {
  const { toast } = useToast();
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | undefined>();
  const { data, isLoading, isError } = useQuery({
    queryKey: ['anomalyCandidates'],
    queryFn: async () => {
      const response = await apiClient.get('/api/anomalies/candidates');
      return response.data.items as AnomalyCandidate[];
    },
    retry: false,
  });

  const { items, source } = resolveAnomalyCandidates({
    apiItems: data,
    isError,
    showInspectionData,
  });
  const summary = buildAnomalyQueueSummary(items);
  const selectedCandidate = useMemo(
    () => items.find((item) => item.candidate_id === selectedCandidateId) || items[0],
    [items, selectedCandidateId],
  );

  const openReviewAction = (candidate: AnomalyCandidate, actionLabel: string) => {
    toast({
      title: actionLabel,
      description: `${candidate.candidate_id} 후보를 작업 대상으로 선택했습니다.`,
    });
  };

  if (isLoading) {
    return (
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <div className="space-y-4 p-16 text-center">
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-amber-500/20 border-t-amber-500" />
          <p className="text-xs font-bold uppercase tracking-widest text-slate-400">
            이상치 후보를 불러오는 중...
          </p>
        </div>
      </Card>
    );
  }

  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-row items-center justify-between gap-6 border-b border-slate-50 p-8">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <LineChart className="h-5 w-5 text-amber-600" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              Anomaly Review Queue
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            회사별 baseline과 current observation을 비교해 올라온 자동 후보를 검토합니다.
          </p>
        </div>
        <div className="rounded-full border border-slate-100 bg-slate-50 px-4 py-2 text-[10px] font-black uppercase tracking-widest text-slate-500">
          {source === 'api' ? 'API DATA' : source === 'demo' ? 'DEMO DATA' : 'EMPTY'}
        </div>
      </CardHeader>

      {(source === 'demo' || isError) && (
        <div className="border-b border-amber-100 bg-amber-50 px-8 py-3 text-xs font-bold text-amber-800">
          {isError
            ? '이상치 API 접근이 막혀 샘플 후보를 표시합니다. artifact 경로 또는 관리자 계정 상태를 확인하세요.'
            : '실제 이상치 API 데이터가 비어 있어 검수용 샘플 후보를 표시합니다.'}
        </div>
      )}

      <CardContent className="space-y-8 p-8">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          <SummaryMetric icon={<Gauge className="h-4 w-4" />} label="전체 후보" value={summary.total} tone="slate" />
          <SummaryMetric icon={<ShieldAlert className="h-4 w-4" />} label="검토 필요" value={summary.suspected} tone="amber" />
          <SummaryMetric icon={<Ban className="h-4 w-4" />} label="계산 차단" value={summary.blocked} tone="red" />
          <SummaryMetric icon={<AlertTriangle className="h-4 w-4" />} label="High" value={summary.highSeverity} tone="indigo" />
          <SummaryMetric icon={<Search className="h-4 w-4" />} label="증빙 필요" value={summary.needsEvidence} tone="blue" />
        </div>

        <div className="grid gap-6 xl:grid-cols-[1.4fr_0.8fr]">
          <div className="overflow-hidden rounded-xl border border-slate-100">
            <Table>
              <TableHeader className="bg-slate-50/60">
                <TableRow className="border-none hover:bg-transparent">
                  <TableHead className="px-5 py-4 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">후보</TableHead>
                  <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">범위</TableHead>
                  <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">자동 상태</TableHead>
                  <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">사유</TableHead>
                  <TableHead className="text-right text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">점수</TableHead>
                  <TableHead className="pr-5 text-right text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">편차</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {items.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={6} className="px-8 py-16 text-center text-sm font-bold text-slate-400">
                      열린 anomaly candidate가 없습니다.
                    </TableCell>
                  </TableRow>
                ) : (
                  items.map((item) => {
                    const meta = STATUS_META[item.auto_status] || STATUS_META.AUTO_WATCH;
                    const StatusIcon = meta.icon;
                    const isSelected = selectedCandidate?.candidate_id === item.candidate_id;

                    return (
                      <TableRow
                        key={item.candidate_id}
                        className={`cursor-pointer border-b border-slate-50 last:border-none ${isSelected ? 'bg-amber-50/60' : 'hover:bg-slate-50/60'}`}
                        onClick={() => setSelectedCandidateId(item.candidate_id)}
                      >
                        <TableCell className="px-5 py-5">
                          <div className="text-sm font-black text-slate-900">{item.candidate_id}</div>
                          <div className="mt-1 text-[11px] font-bold uppercase tracking-widest text-slate-400">
                            {item.company_id} / {item.site_id}
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="text-sm font-bold text-slate-800">{formatCandidatePeriod(item)}</div>
                          <div className="mt-1 text-[11px] font-bold uppercase tracking-widest text-slate-400">
                            {activityLabel(item.activity_type)}
                          </div>
                        </TableCell>
                        <TableCell>
                          <Badge variant="outline" className={`gap-1.5 rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-wider ${meta.className}`}>
                            <StatusIcon className="h-3 w-3 stroke-[3]" />
                            {autoStatusLabel(item.auto_status)}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <div className="text-sm font-bold text-slate-700">{reasonCodeLabel(item.reason_code)}</div>
                          <div className="mt-1 text-[11px] font-medium text-slate-400">{item.metric}</div>
                        </TableCell>
                        <TableCell className="text-right text-sm font-black text-slate-900">
                          {formatAnomalyScore(item.score)}
                        </TableCell>
                        <TableCell className="pr-5 text-right text-sm font-black text-red-600">
                          {formatDelta(item.delta_pct)}
                        </TableCell>
                      </TableRow>
                    );
                  })
                )}
              </TableBody>
            </Table>
          </div>

          {selectedCandidate && (
            <aside className="rounded-xl border border-slate-100 bg-slate-50/60 p-5">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <div className="text-[10px] font-black uppercase tracking-[0.16em] text-slate-400">선택 후보</div>
                  <h3 className="mt-1 text-xl font-black tracking-tight text-slate-900">
                    {selectedCandidate.candidate_id}
                  </h3>
                </div>
                <Badge variant="outline" className="rounded-lg border-slate-200 bg-white px-3 py-1 text-[10px] font-black uppercase tracking-widest text-slate-500">
                  {selectedCandidate.severity}
                </Badge>
              </div>

              <div className="mt-6 grid grid-cols-2 gap-3">
                <MiniValue label="baseline" value={String(selectedCandidate.baseline_value)} />
                <MiniValue label="observed" value={String(selectedCandidate.observed_value)} />
                <MiniValue label="window" value={`${selectedCandidate.baseline_window_start} ~ ${selectedCandidate.baseline_window_end}`} />
                <MiniValue label="period" value={formatCandidatePeriod(selectedCandidate)} />
              </div>

              <div className="mt-6 space-y-2 rounded-xl bg-white p-4">
                <div className="text-[10px] font-black uppercase tracking-[0.16em] text-slate-400">판정 근거</div>
                <p className="text-sm font-bold leading-relaxed text-slate-700">
                  {reasonCodeLabel(selectedCandidate.reason_code)} / {activityLabel(selectedCandidate.activity_type)} / baseline 대비 {formatDelta(selectedCandidate.delta_pct)}
                </p>
                <p className="text-xs font-medium leading-relaxed text-slate-400">
                  {selectedCandidate.line_id} · {selectedCandidate.meter_id}
                </p>
              </div>

              <div className="mt-5 grid grid-cols-2 gap-2">
                <Button
                  type="button"
                  className="h-10 rounded-xl bg-slate-900 text-[11px] font-black uppercase tracking-widest text-white hover:bg-slate-800"
                  onClick={() => openReviewAction(selectedCandidate, '이상치 확인')}
                >
                  Confirm
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  className="h-10 rounded-xl bg-white text-[11px] font-black uppercase tracking-widest"
                  onClick={() => openReviewAction(selectedCandidate, '오탐 처리')}
                >
                  Dismiss
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  className="h-10 rounded-xl bg-white text-[11px] font-black uppercase tracking-widest"
                  onClick={() => openReviewAction(selectedCandidate, '증빙 요청')}
                >
                  Evidence
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  className="h-10 rounded-xl bg-white text-[11px] font-black uppercase tracking-widest"
                  onClick={() => openReviewAction(selectedCandidate, '예외 인정')}
                >
                  Exception
                </Button>
              </div>
            </aside>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

function SummaryMetric({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone: 'slate' | 'amber' | 'red' | 'indigo' | 'blue';
}) {
  const toneClass = {
    slate: 'bg-slate-50 text-slate-700',
    amber: 'bg-amber-50 text-amber-700',
    red: 'bg-red-50 text-red-700',
    indigo: 'bg-indigo-50 text-indigo-700',
    blue: 'bg-blue-50 text-blue-700',
  }[tone];

  return (
    <div className="rounded-xl border border-slate-100 p-4">
      <div className={`mb-3 flex h-9 w-9 items-center justify-center rounded-lg ${toneClass}`}>{icon}</div>
      <div className="text-[11px] font-black uppercase tracking-[0.12em] text-slate-400">{label}</div>
      <div className="mt-1 text-3xl font-black tracking-tight text-slate-900">{value}</div>
    </div>
  );
}

function MiniValue({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-100 bg-white p-3">
      <div className="text-[10px] font-black uppercase tracking-[0.12em] text-slate-400">{label}</div>
      <div className="mt-1 truncate text-sm font-black text-slate-900" title={value}>
        {value}
      </div>
    </div>
  );
}
