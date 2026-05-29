'use client';

import React, { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, GitCompareArrows, Hourglass, ShieldAlert } from 'lucide-react';
import apiClient from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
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
  buildAnalysisComparisonRows,
  resolveAnalysisComparisons,
} from './reviewQueueModel';

interface AnalysisComparisonPanelProps {
  showInspectionData?: boolean;
  extraItems?: AnalysisComparison[];
}

interface AnalysisRun {
  analysis_run_id: string;
}

interface AnalysisQueueItem {
  queue_item_id: string;
}

function differenceBadgeClass(differenceType: string) {
  if (differenceType === 'NO_VALUE_CHANGE') return 'border-emerald-100 bg-emerald-50 text-emerald-700';
  if (differenceType === 'CORRECTED_VALUE') return 'border-blue-100 bg-blue-50 text-blue-700';
  if (differenceType === 'UNRESOLVED') return 'border-amber-100 bg-amber-50 text-amber-700';
  if (differenceType === 'NOT_APPLIED') return 'border-slate-100 bg-slate-50 text-slate-600';
  return 'border-violet-100 bg-violet-50 text-violet-700';
}

export default function AnalysisComparisonPanel({
  showInspectionData = false,
  extraItems = [],
}: AnalysisComparisonPanelProps) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['analysisComparison'],
    queryFn: async () => {
      const runsResponse = await apiClient.get('/api/analysis-runs');
      const runs = runsResponse.data.items as AnalysisRun[];
      const runId = runs[0]?.analysis_run_id;
      if (!runId) return [];

      const queueResponse = await apiClient.get(`/api/analysis-runs/${runId}/review-queue`);
      const queueItems = queueResponse.data.items as AnalysisQueueItem[];
      const comparisonResponses = await Promise.all(
        queueItems.map((item) =>
          apiClient.get(`/api/analysis-runs/${runId}/review-queue/${item.queue_item_id}/comparison`),
        ),
      );

      return comparisonResponses.map((response) => response.data as AnalysisComparison);
    },
    retry: false,
  });

  const { items, source } = resolveAnalysisComparisons({
    apiItems: data,
    isError,
    showInspectionData,
  });
  const displayItems = useMemo(() => [...items, ...extraItems], [extraItems, items]);
  const rows = useMemo(() => buildAnalysisComparisonRows(displayItems), [displayItems]);
  const appliedCount = rows.filter((row) => row.applied_policy).length;
  const blockedCount = rows.filter((row) => row.difference_type === 'UNRESOLVED').length;

  if (isLoading && extraItems.length === 0) {
    return (
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <div className="space-y-4 p-12 text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-slate-300/30 border-t-slate-700" />
          <p className="text-xs font-bold uppercase tracking-widest text-slate-400">
            Loading analysis comparison...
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
            <GitCompareArrows className="h-5 w-5 text-slate-900" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              Analysis Apply Comparison
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            Raw input, initial auto result, review state, applied result, and final difference in one queue view.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className="rounded-full border-slate-100 bg-slate-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-slate-500">
            {extraItems.length > 0
              ? `${source === 'api' ? 'API' : source === 'demo' ? 'DEMO' : 'EMPTY'} + INJECTION`
              : source === 'api'
                ? 'API DATA'
                : source === 'demo'
                  ? 'DEMO DATA'
                  : 'EMPTY'}
          </Badge>
          <Badge variant="outline" className="rounded-full border-emerald-100 bg-emerald-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-emerald-700">
            {appliedCount} applied
          </Badge>
          <Badge variant="outline" className="rounded-full border-amber-100 bg-amber-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-amber-700">
            {blockedCount} blocked
          </Badge>
        </div>
      </CardHeader>

      {(source === 'demo' || isError) && (
        <div className="border-b border-amber-100 bg-amber-50 px-8 py-3 text-xs font-bold text-amber-800">
          Analysis API access is unavailable from the dashboard, so sample comparison rows are displayed.
        </div>
      )}

      <CardContent className="p-0">
        <Table>
          <TableHeader className="bg-slate-50/30">
            <TableRow className="border-none hover:bg-transparent">
              <TableHead className="px-8 py-5 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Queue item</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Raw input</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Initial result</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Review</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Applied</TableHead>
              <TableHead className="pr-8 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Difference</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="px-8 py-12 text-center text-sm font-bold text-slate-400">
                  No analysis comparison rows are available.
                </TableCell>
              </TableRow>
            ) : (
              rows.map((row) => (
                <TableRow key={row.queue_item_id} className="border-b border-slate-50 last:border-none hover:bg-slate-50/50">
                  <TableCell className="px-8 py-6">
                    <div className="text-sm font-black text-slate-900">{row.queue_item_id}</div>
                    <div className="mt-1 max-w-[260px] truncate text-[11px] font-bold text-slate-400" title={row.target_label}>
                      {row.item_type} / {row.target_label}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <div className="truncate text-sm font-bold text-slate-700" title={row.raw_value || 'empty'}>
                      {row.raw_value || 'empty'}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <div className="truncate text-sm font-black text-slate-900" title={row.initial_value}>
                      {row.initial_value || '-'}
                    </div>
                    <div className="mt-1 text-[11px] font-bold text-slate-400">{row.initial_policy}</div>
                  </TableCell>
                  <TableCell className="max-w-[220px]">
                    <div className="flex items-center gap-2 text-sm font-bold text-slate-700">
                      {row.resolution_status === 'RESOLVED' ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                      ) : row.resolution_status === 'RFI_PENDING' ? (
                        <ShieldAlert className="h-4 w-4 text-amber-600" />
                      ) : (
                        <Hourglass className="h-4 w-4 text-slate-400" />
                      )}
                      <span className="truncate">{row.review_label}</span>
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <div className="truncate text-sm font-black text-slate-900" title={row.final_value_label}>
                      {row.final_value_label}
                    </div>
                    <div className="mt-1 text-[11px] font-bold text-slate-400">{row.applied_policy || 'no policy'}</div>
                  </TableCell>
                  <TableCell className="max-w-[260px] pr-8">
                    <Badge variant="outline" className={`rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-wider ${differenceBadgeClass(row.difference_type)}`}>
                      {row.difference_label}
                    </Badge>
                    <div className="mt-2 line-clamp-2 text-[11px] font-medium leading-relaxed text-slate-400" title={row.difference_summary}>
                      {row.difference_summary}
                    </div>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
