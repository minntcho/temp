'use client';

import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, Bot, CheckCircle2, Gauge, ListChecks, Search } from 'lucide-react';
import apiClient from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  AgentDraft,
  ReviewQueueItem,
  buildReviewQueueSummary,
  resolveReviewQueueItems,
} from './reviewQueueModel';

interface ReviewQueueSummaryPanelProps {
  showInspectionData?: boolean;
  agentDraftsByItemKey?: Record<string, AgentDraft>;
  extraItems?: ReviewQueueItem[];
}

export default function ReviewQueueSummaryPanel({
  showInspectionData = false,
  agentDraftsByItemKey = {},
  extraItems = [],
}: ReviewQueueSummaryPanelProps) {
  const { data, isError } = useQuery({
    queryKey: ['reviewQueue'],
    queryFn: async () => {
      const response = await apiClient.get('/api/governance/review-queue');
      return response.data.items as ReviewQueueItem[];
    },
    retry: false,
  });

  const { items, source } = resolveReviewQueueItems({
    apiItems: data,
    isError,
    showInspectionData,
  });
  const displayItems = [...items, ...extraItems];
  const summary = buildReviewQueueSummary(displayItems, agentDraftsByItemKey);
  const maxCount = Math.max(summary.totalOpen, 1);
  const distribution = [
    { label: '후보 매칭', value: summary.mappedCandidates, className: 'bg-emerald-500' },
    { label: '복수 후보', value: summary.ambiguousCandidates, className: 'bg-blue-500' },
    { label: '수치 이상', value: summary.numericOutliers, className: 'bg-amber-500' },
    { label: '증빙 필요', value: summary.evidenceRequired, className: 'bg-red-500' },
  ];

  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-row items-center justify-between border-b border-slate-50 p-8">
        <div>
          <div className="flex items-center gap-2">
            <ListChecks className="h-5 w-5 text-slate-900" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              작업 큐 요약
            </CardTitle>
          </div>
          <p className="mt-1 text-[13px] font-medium text-slate-400">
            관리자가 지금 처리해야 할 검토 상태를 먼저 보여줍니다.
          </p>
        </div>
        <div className="rounded-full border border-slate-100 bg-slate-50 px-4 py-2 text-[10px] font-black uppercase tracking-widest text-slate-500">
          {extraItems.length > 0
            ? `${source === 'api' ? 'API' : source === 'demo' ? 'DEMO' : 'EMPTY'} + INJECTION`
            : source === 'api'
              ? 'API DATA'
              : source === 'demo'
                ? 'DEMO DATA'
                : 'EMPTY'}
        </div>
      </CardHeader>
      <CardContent className="space-y-8 p-8">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Metric icon={<ListChecks className="h-4 w-4" />} label="열린 검토" value={summary.totalOpen} tone="slate" />
          <Metric icon={<AlertTriangle className="h-4 w-4" />} label="증빙 필요" value={summary.evidenceRequired} tone="red" />
          <Metric icon={<Gauge className="h-4 w-4" />} label="수치 이상" value={summary.numericOutliers} tone="amber" />
          <Metric icon={<Bot className="h-4 w-4" />} label="AI 초안 대기" value={summary.aiPending} tone="indigo" />
        </div>

        <div className="grid gap-6 lg:grid-cols-[1.2fr_0.8fr]">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="text-xs font-black uppercase tracking-[0.15em] text-slate-400">
                검토 사유 분포
              </div>
              <div className="text-xs font-bold text-slate-400">
                클릭 필터는 다음 조각에서 연결
              </div>
            </div>
            <div className="space-y-3">
              {distribution.map((item) => (
                <div key={item.label} className="grid grid-cols-[86px_1fr_32px] items-center gap-3">
                  <span className="text-xs font-bold text-slate-500">{item.label}</span>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${item.className}`}
                      style={{ width: `${Math.round((item.value / maxCount) * 100)}%` }}
                    />
                  </div>
                  <span className="text-right text-xs font-black text-slate-900">{item.value}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <MiniSignal icon={<CheckCircle2 className="h-4 w-4" />} label="AI 작성됨" value={summary.aiDrafted} />
            <MiniSignal icon={<Search className="h-4 w-4" />} label="후보 확인" value={summary.mappedCandidates + summary.ambiguousCandidates} />
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function Metric({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone: 'slate' | 'red' | 'amber' | 'indigo';
}) {
  const toneClass = {
    slate: 'bg-slate-50 text-slate-700',
    red: 'bg-red-50 text-red-700',
    amber: 'bg-amber-50 text-amber-700',
    indigo: 'bg-indigo-50 text-indigo-700',
  }[tone];

  return (
    <div className="rounded-xl border border-slate-100 p-4">
      <div className={`mb-3 flex h-9 w-9 items-center justify-center rounded-lg ${toneClass}`}>{icon}</div>
      <div className="text-[11px] font-black uppercase tracking-[0.12em] text-slate-400">{label}</div>
      <div className="mt-1 text-3xl font-black tracking-tight text-slate-900">{value}</div>
    </div>
  );
}

function MiniSignal({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
}) {
  return (
    <div className="rounded-xl border border-slate-100 bg-slate-50/60 p-4">
      <div className="flex items-center gap-2 text-slate-500">
        {icon}
        <span className="text-[11px] font-black uppercase tracking-[0.12em]">{label}</span>
      </div>
      <div className="mt-3 text-2xl font-black text-slate-900">{value}</div>
    </div>
  );
}
