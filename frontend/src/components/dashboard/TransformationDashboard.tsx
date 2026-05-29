'use client';

import React, { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, Bot, GitCompareArrows, Table2 } from 'lucide-react';
import apiClient from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import AnalysisComparisonPanel from './AnalysisComparisonPanel';
import ReviewEventHistoryPanel from './ReviewEventHistoryPanel';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  AnalysisComparison,
  AgentDraft,
  ReviewQueueItem,
  actionLabel,
  buildTransformationRows,
  resolveReviewQueueItems,
} from './reviewQueueModel';
import type { InjectionReviewEvent } from './injectionWorkflowModel';

interface TransformationDashboardProps {
  showInspectionData?: boolean;
  agentDraftsByItemKey: Record<string, AgentDraft>;
  extraItems?: ReviewQueueItem[];
  extraComparisons?: AnalysisComparison[];
  reviewEvents?: InjectionReviewEvent[];
  onBackToQueue?: () => void;
}

function decisionBadge(label: string) {
  if (label === 'AI draft') {
    return (
      <Badge variant="outline" className="rounded-lg border-indigo-100 bg-indigo-50 px-3 py-1 text-[10px] font-black uppercase tracking-wider text-indigo-700">
        AI 초안
      </Badge>
    );
  }

  return (
    <Badge variant="outline" className="rounded-lg border-slate-100 bg-slate-50 px-3 py-1 text-[10px] font-black uppercase tracking-wider text-slate-500">
      대기
    </Badge>
  );
}

export default function TransformationDashboard({
  showInspectionData = false,
  agentDraftsByItemKey,
  extraItems = [],
  extraComparisons = [],
  reviewEvents = [],
  onBackToQueue,
}: TransformationDashboardProps) {
  const { data, isLoading, isError } = useQuery({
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
  const displayItems = useMemo(() => [...items, ...extraItems], [items, extraItems]);
  const rows = useMemo(
    () => buildTransformationRows(displayItems, agentDraftsByItemKey),
    [displayItems, agentDraftsByItemKey],
  );

  const draftCount = Object.keys(agentDraftsByItemKey).length;

  if (isLoading) {
    return (
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <div className="space-y-4 p-16 text-center">
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-indigo-500/20 border-t-indigo-500" />
          <p className="text-xs font-bold uppercase tracking-widest text-slate-400">
            변환 기록을 구성하는 중...
          </p>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-row items-center justify-between gap-6 border-b border-slate-50 p-8">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <GitCompareArrows className="h-5 w-5 text-indigo-600" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              변환 대시보드
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            raw 데이터, SL 후보, AI 초안, 최종 확정 후보를 한 줄에서 비교합니다.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className="rounded-full border-indigo-100 bg-indigo-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-indigo-600">
            {draftCount} AI drafts
          </Badge>
          <Button
            type="button"
            variant="outline"
            className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest"
            onClick={onBackToQueue}
          >
            <Table2 className="h-3.5 w-3.5" />
            검토 큐
          </Button>
        </div>
      </CardHeader>

      {(source === 'demo' || isError) && (
        <div className="border-b border-amber-100 bg-amber-50 px-8 py-3 text-xs font-bold text-amber-800">
          {isError
            ? '백엔드 API 접근이 막혀 샘플 데이터를 표시합니다.'
            : '실제 API 데이터가 비어 있어 검수용 샘플 데이터를 표시합니다.'}
        </div>
      )}

      <CardContent className="p-0">
        <Table>
          <TableHeader className="bg-slate-50/30">
            <TableRow className="border-none hover:bg-transparent">
              <TableHead className="px-8 py-5 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">제출 / 필드</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">원본</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">정규화</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">SL 후보</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">AI 초안</TableHead>
              <TableHead className="pr-8 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">확정 후보</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="px-8 py-16 text-center text-sm font-bold text-slate-400">
                  변환 대시보드에 표시할 review item이 없습니다.
                </TableCell>
              </TableRow>
            ) : (
              rows.map((row) => (
                <TableRow key={row.item_key} className="border-b border-slate-50 last:border-none hover:bg-slate-50/50">
                  <TableCell className="px-8 py-6">
                    <div className="text-sm font-black text-slate-900">{row.submission_label}</div>
                    <div className="mt-1 text-xs font-black uppercase tracking-widest text-slate-400">
                      {row.field_label}
                    </div>
                    <div className="mt-2">{decisionBadge(row.decision_label)}</div>
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <div className="truncate text-sm font-bold text-slate-900" title={row.raw_value}>
                      {row.raw_value}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-sm font-bold text-slate-700" title={row.normalized_value}>
                        {row.normalized_value}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5 shrink-0 text-slate-300" />
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[260px]">
                    <div className="truncate text-sm font-bold text-slate-700" title={row.sl_summary}>
                      {row.sl_summary}
                    </div>
                    <div className="mt-1 text-[11px] font-medium text-slate-400">
                      {row.sl_decision} · {row.confidence_label}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[360px]">
                    <div className="line-clamp-2 text-xs font-medium leading-relaxed text-slate-600" title={row.ai_summary}>
                      <Bot className="mr-1 inline h-3.5 w-3.5 text-indigo-500" />
                      {row.ai_summary}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[240px] pr-8">
                    <div className="truncate text-sm font-black text-slate-900" title={row.final_value}>
                      {row.final_value}
                    </div>
                    <div className="mt-1 text-[11px] font-bold text-slate-400">
                      {actionLabel(row.admin_action)}
                    </div>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </CardContent>
      </Card>
      <AnalysisComparisonPanel
        showInspectionData={showInspectionData}
        extraItems={extraComparisons}
      />
      <ReviewEventHistoryPanel events={reviewEvents} />
    </div>
  );
}
