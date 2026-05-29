'use client';

import React from 'react';
import {
  ArrowRight,
  DatabaseZap,
  FileJson2,
  ListChecks,
  LineChart,
  Play,
  RotateCcw,
  SlidersHorizontal,
  Workflow,
} from 'lucide-react';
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
import {
  InjectionWorkflowState,
  buildInjectionReviewQueueRows,
  buildInjectionWorkflowSummary,
} from './injectionWorkflowModel';

interface InjectionWorkflowPanelProps {
  state: InjectionWorkflowState;
  retentionCount: number;
  onInjectBatch: () => void;
  onRetentionCountChange: (count: number) => void;
  onApplyRetention: () => void;
  onResetWorkflow: () => void;
  onOpenReviewQueue?: () => void;
  onOpenAnomalyReview?: () => void;
}

function statusClass(status: string) {
  if (status === 'AUTO_BLOCKED') return 'border-red-100 bg-red-50 text-red-700';
  if (status === 'AUTO_SUSPECTED') return 'border-amber-100 bg-amber-50 text-amber-700';
  if (status === 'AUTO_WATCH') return 'border-blue-100 bg-blue-50 text-blue-700';
  return 'border-slate-100 bg-slate-50 text-slate-600';
}

export default function InjectionWorkflowPanel({
  state,
  retentionCount,
  onInjectBatch,
  onRetentionCountChange,
  onApplyRetention,
  onResetWorkflow,
  onOpenReviewQueue,
  onOpenAnomalyReview,
}: InjectionWorkflowPanelProps) {
  const summary = buildInjectionWorkflowSummary(state);
  const queueRows = buildInjectionReviewQueueRows(state);
  const anomalyRows = queueRows.filter((row) => row.item_type === 'ANOMALY_REVIEW');
  const currentBatch = state.currentBatch;
  const maxRetentionCount = summary.injectedBatchCount;
  const clampedRetentionCount = Math.max(0, Math.min(retentionCount, maxRetentionCount));
  const hasInjectedBatches = maxRetentionCount > 0;

  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-col items-start justify-between gap-6 border-b border-slate-50 p-8 xl:flex-row">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <DatabaseZap className="h-5 w-5 text-blue-600" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              데이터 주입 실행
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            baseline seed 위에 injection batch를 추가하고, 자동 분석 결과가 검토 큐로 투영되는 흐름입니다.
          </p>
        </div>
        <div className="flex w-full flex-wrap items-center gap-3 xl:w-auto xl:justify-end">
          <Badge variant="outline" className="rounded-full border-slate-100 bg-slate-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-slate-500">
            {summary.seedLabel}
          </Badge>
          <Button
            type="button"
            className="h-10 rounded-xl bg-slate-900 px-4 text-[11px] font-black uppercase tracking-widest text-white hover:bg-slate-800"
            onClick={onInjectBatch}
          >
            <Play className="h-3.5 w-3.5" />
            Inject batch
          </Button>
          <Button
            type="button"
            variant="outline"
            className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest"
            onClick={onResetWorkflow}
            disabled={!hasInjectedBatches}
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-6 p-8">
        <div className="grid gap-4 lg:grid-cols-4">
          <Metric icon={<FileJson2 className="h-4 w-4" />} label="Latest batch" value={summary.batchLabel} />
          <Metric icon={<Workflow className="h-4 w-4" />} label="Latest analysis" value={summary.analysisRunLabel} />
          <Metric icon={<ArrowRight className="h-4 w-4" />} label="Injected batches" value={String(summary.injectedBatchCount)} />
          <Metric icon={<ListChecks className="h-4 w-4" />} label="Queue items total" value={String(summary.queueItemCount)} />
        </div>

        <div className="rounded-xl border border-slate-100 bg-slate-50/50 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4 text-blue-600" />
              <div>
                <div className="text-[11px] font-black uppercase tracking-[0.14em] text-slate-400">
                  Range delete
                </div>
                <div className="mt-1 text-xs font-bold text-slate-500">
                  Keep latest batches and remove older injected rows from the preview state.
                </div>
              </div>
            </div>
            <Badge variant="outline" className="rounded-full border-slate-100 bg-white px-3 py-1 text-[10px] font-black uppercase tracking-widest text-slate-500">
              Keep {clampedRetentionCount} / {maxRetentionCount}
            </Badge>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_120px_auto]">
            <input
              type="range"
              min={0}
              max={maxRetentionCount}
              value={clampedRetentionCount}
              disabled={!hasInjectedBatches}
              onChange={(event) => onRetentionCountChange(Number(event.target.value))}
              className="h-10 w-full accent-blue-600 disabled:opacity-40"
              aria-label="Keep latest injected batches"
            />
            <input
              type="number"
              min={0}
              max={maxRetentionCount}
              value={clampedRetentionCount}
              disabled={!hasInjectedBatches}
              onChange={(event) => onRetentionCountChange(Number(event.target.value))}
              className="h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm font-black text-slate-900 outline-none disabled:opacity-40"
              aria-label="Keep latest batch count"
            />
            <Button
              type="button"
              variant="outline"
              className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest"
              disabled={!hasInjectedBatches}
              onClick={onApplyRetention}
            >
              Apply range
            </Button>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-[0.75fr_1.25fr]">
          <div className="rounded-xl border border-slate-100 bg-slate-50/50 p-5">
            <div className="text-[11px] font-black uppercase tracking-[0.14em] text-slate-400">
              Current artifact state
            </div>
            <div className="mt-4 space-y-3 text-sm font-bold">
              <StateLine label="period" value={currentBatch?.period ?? '-'} />
              <StateLine label="scenario" value={currentBatch?.scenario_id ?? '-'} />
              <StateLine label="random_seed" value={currentBatch ? String(currentBatch.random_seed) : '-'} />
              <StateLine label="latest_submitted_rows" value={currentBatch ? String(currentBatch.submitted_row_count) : '-'} />
              <StateLine label="submitted_rows_total" value={String(summary.submittedRowCount)} />
              <StateLine label="initial_results_total" value={String(summary.initialResultCount)} />
            </div>
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-100">
            <Table>
              <TableHeader className="bg-slate-50">
                <TableRow className="border-slate-100 hover:bg-transparent">
                  <TableHead className="px-5 py-4 text-[10px] font-black uppercase tracking-[0.14em] text-slate-400">Queue</TableHead>
                  <TableHead className="text-[10px] font-black uppercase tracking-[0.14em] text-slate-400">Type</TableHead>
                  <TableHead className="text-[10px] font-black uppercase tracking-[0.14em] text-slate-400">Target</TableHead>
                  <TableHead className="pr-5 text-[10px] font-black uppercase tracking-[0.14em] text-slate-400">Reason</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {queueRows.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={4} className="px-5 py-10 text-center text-sm font-bold text-slate-400">
                      Inject batch를 누르면 review queue projection이 표시됩니다.
                    </TableCell>
                  </TableRow>
                ) : (
                  queueRows.map((row) => (
                    <TableRow key={row.queue_item_id} className="border-slate-50">
                      <TableCell className="px-5 py-4 text-sm font-black text-slate-900">{row.queue_item_id}</TableCell>
                      <TableCell>
                        <Badge variant="outline" className={`rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-wider ${statusClass(row.auto_status)}`}>
                          {row.item_type}
                        </Badge>
                      </TableCell>
                      <TableCell className="max-w-[220px] truncate text-sm font-bold text-slate-700" title={row.target_label}>
                        {row.target_label}
                      </TableCell>
                      <TableCell className="max-w-[360px] pr-5 text-xs font-medium leading-relaxed text-slate-500" title={row.reason}>
                        {row.reason}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </div>

        {queueRows.length > 0 && (
          <div className="flex flex-wrap justify-end gap-3">
            <Button
              type="button"
              variant="outline"
              className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest"
              onClick={onOpenReviewQueue}
            >
              <ListChecks className="h-3.5 w-3.5" />
              Open review queue
            </Button>
            <Button
              type="button"
              variant="outline"
              className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest"
              onClick={onOpenAnomalyReview}
              disabled={anomalyRows.length === 0}
            >
              <LineChart className="h-3.5 w-3.5" />
              Open anomaly review
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function Metric({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-xl border border-slate-100 p-4">
      <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-700">
        {icon}
      </div>
      <div className="text-[11px] font-black uppercase tracking-[0.12em] text-slate-400">{label}</div>
      <div className="mt-1 truncate text-lg font-black tracking-tight text-slate-900" title={value}>
        {value}
      </div>
    </div>
  );
}

function StateLine({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="text-[11px] font-black uppercase tracking-[0.12em] text-slate-400">{label}</span>
      <span className="truncate text-right text-sm font-black text-slate-900" title={value}>{value}</span>
    </div>
  );
}
