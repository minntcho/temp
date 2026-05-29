'use client';

import React from 'react';
import { Clock3, History, ShieldCheck } from 'lucide-react';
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
import type { InjectionReviewEvent } from './injectionWorkflowModel';

interface ReviewEventHistoryPanelProps {
  events: InjectionReviewEvent[];
}

function statusClass(status: string) {
  if (status === 'RESOLVED') return 'border-emerald-100 bg-emerald-50 text-emerald-700';
  if (status === 'RFI_PENDING') return 'border-amber-100 bg-amber-50 text-amber-700';
  return 'border-slate-100 bg-slate-50 text-slate-600';
}

export default function ReviewEventHistoryPanel({
  events,
}: ReviewEventHistoryPanelProps) {
  const orderedEvents = [...events].sort((a, b) => a.sequence - b.sequence);
  const resolvedCount = orderedEvents.filter((event) => event.resolution_status === 'RESOLVED').length;
  const pendingCount = orderedEvents.filter((event) => event.resolution_status === 'RFI_PENDING').length;

  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-row items-center justify-between gap-6 border-b border-slate-50 p-8">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <History className="h-5 w-5 text-slate-900" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              Review Event History
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            Manager actions are kept as an append-only local log before backend persistence is added.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className="rounded-full border-slate-100 bg-slate-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-slate-500">
            {orderedEvents.length} events
          </Badge>
          <Badge variant="outline" className="rounded-full border-emerald-100 bg-emerald-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-emerald-700">
            {resolvedCount} resolved
          </Badge>
          <Badge variant="outline" className="rounded-full border-amber-100 bg-amber-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-amber-700">
            {pendingCount} evidence
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="p-0">
        <Table>
          <TableHeader className="bg-slate-50/30">
            <TableRow className="border-none hover:bg-transparent">
              <TableHead className="px-8 py-5 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Seq</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Queue</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Action</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Review state</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Apply policy</TableHead>
              <TableHead className="pr-8 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">Created</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {orderedEvents.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="px-8 py-12 text-center text-sm font-bold text-slate-400">
                  아직 기록된 review event가 없습니다.
                </TableCell>
              </TableRow>
            ) : (
              orderedEvents.map((event) => (
                <TableRow key={event.review_event_id} className="border-b border-slate-50 last:border-none hover:bg-slate-50/50">
                  <TableCell className="px-8 py-6 text-sm font-black text-slate-900">
                    #{String(event.sequence).padStart(4, '0')}
                  </TableCell>
                  <TableCell className="max-w-[180px]">
                    <div className="text-sm font-black text-slate-900">{event.queue_item_id}</div>
                    <div className="mt-1 truncate text-[11px] font-bold text-slate-400" title={event.analysis_run_id}>
                      {event.analysis_run_id}
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[220px]">
                    <div className="flex items-center gap-2 text-sm font-black text-slate-800">
                      <ShieldCheck className="h-4 w-4 text-blue-600" />
                      <span className="truncate">{event.action}</span>
                    </div>
                  </TableCell>
                  <TableCell className="max-w-[260px]">
                    <Badge variant="outline" className={`rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-wider ${statusClass(event.resolution_status)}`}>
                      {event.review_status} / {event.resolution_status}
                    </Badge>
                  </TableCell>
                  <TableCell className="max-w-[220px]">
                    <div className="truncate text-sm font-bold text-slate-700" title={event.applied_policy}>
                      {event.applied_policy}
                    </div>
                  </TableCell>
                  <TableCell className="pr-8">
                    <div className="flex items-center gap-2 text-xs font-bold text-slate-400">
                      <Clock3 className="h-3.5 w-3.5" />
                      <span>{event.created_at}</span>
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
