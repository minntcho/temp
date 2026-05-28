'use client';

import React from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  FileQuestion,
  Gauge,
  Search,
  Table2,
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

interface ReviewQueuePanelProps {
  showInspectionData?: boolean;
}

interface ReviewCandidate {
  entity_id?: string;
  canonical_name?: string;
  matched_alias?: string;
  similarity_score?: number;
  message?: string;
  observed?: number;
  baseline?: number;
}

interface ReviewQueueItem {
  review_item_id?: number;
  sub_id?: number;
  field_path: string;
  field_label?: string;
  raw_value: string | number;
  normalized_value?: string | number;
  engine: string;
  decision: string;
  candidate_json: ReviewCandidate[];
  confidence?: number;
  ai_status?: string;
  admin_action?: string;
  queue_status?: string;
  rfi_template_draft?: string | null;
  created_at?: string | null;
}

const DEMO_REVIEW_ITEMS: ReviewQueueItem[] = [
  {
    review_item_id: 90001,
    sub_id: 123,
    field_path: 'activity_data.raw_input',
    field_label: '소재명',
    raw_value: '铝板',
    normalized_value: '铝板',
    engine: 'sklearn',
    decision: 'mapped_candidate',
    candidate_json: [
      {
        entity_id: 'MAT_ALUMINUM_SHEET',
        canonical_name: 'Aluminum Sheet',
        matched_alias: '铝板',
        similarity_score: 1,
      },
    ],
    confidence: 1,
    ai_status: 'not_run',
    admin_action: 'match_existing_material',
    queue_status: 'OPEN',
  },
  {
    review_item_id: 90002,
    sub_id: 123,
    field_path: 'activity_data.total_power',
    field_label: '전력량',
    raw_value: '12000 kWh',
    normalized_value: '12 MWh',
    engine: 'sklearn',
    decision: 'numeric_outlier',
    candidate_json: [
      {
        message: 'mock baseline 대비 전력 사용량이 큽니다.',
        observed: 12000,
        baseline: 10000,
      },
    ],
    confidence: 0.87,
    ai_status: 'not_run',
    admin_action: 'review_numeric_outlier',
    queue_status: 'OPEN',
  },
  {
    review_item_id: 90003,
    sub_id: 124,
    field_path: 'activity_data.raw_input',
    field_label: '소재명',
    raw_value: '高导热复合片',
    normalized_value: '高导热复合片',
    engine: 'sklearn',
    decision: 'evidence_required',
    candidate_json: [],
    confidence: 0.12,
    ai_status: 'not_run',
    admin_action: 'request_evidence',
    queue_status: 'OPEN',
    rfi_template_draft: 'MSDS 또는 사양서를 증빙으로 첨부해 주세요.',
  },
];

const DECISION_META: Record<
  string,
  {
    label: string;
    icon: React.ElementType;
    className: string;
  }
> = {
  mapped_candidate: {
    label: '후보 매칭',
    icon: CheckCircle2,
    className: 'border-emerald-100 bg-emerald-50 text-emerald-700',
  },
  ambiguous_candidates: {
    label: '복수 후보',
    icon: Search,
    className: 'border-blue-100 bg-blue-50 text-blue-700',
  },
  numeric_outlier: {
    label: '수치 이상',
    icon: Gauge,
    className: 'border-amber-100 bg-amber-50 text-amber-700',
  },
  new_catalog_candidate: {
    label: '신규 후보',
    icon: FileQuestion,
    className: 'border-violet-100 bg-violet-50 text-violet-700',
  },
  evidence_required: {
    label: '증빙 필요',
    icon: AlertTriangle,
    className: 'border-red-100 bg-red-50 text-red-700',
  },
};

function formatConfidence(confidence?: number) {
  if (confidence === undefined || confidence === null) return '-';
  return `${Math.round(confidence * 100)}%`;
}

function candidateSummary(item: ReviewQueueItem) {
  const first = item.candidate_json?.[0];
  if (!first) return '후보 없음';
  if (first.entity_id) {
    return `${first.entity_id}${first.canonical_name ? ` · ${first.canonical_name}` : ''}`;
  }
  return first.message || '검토 신호 있음';
}

function actionLabel(action?: string) {
  const labels: Record<string, string> = {
    match_existing_material: '매칭 승인',
    review_numeric_outlier: '수치 확인',
    request_evidence: '증빙 요청',
    review_new_catalog_candidate: '신규 검토',
  };
  return labels[action || ''] || '직접 확인';
}

export default function ReviewQueuePanel({ showInspectionData = false }: ReviewQueuePanelProps) {
  const { toast } = useToast();
  const { data, isLoading, isError } = useQuery({
    queryKey: ['reviewQueue'],
    queryFn: async () => {
      const response = await apiClient.get('/api/governance/review-queue');
      return response.data.items as ReviewQueueItem[];
    },
    retry: false,
  });

  const items = showInspectionData
    ? [...(data || []), ...DEMO_REVIEW_ITEMS]
    : data?.length
      ? data
      : isError
        ? DEMO_REVIEW_ITEMS
        : [];

  const explainNextPr = (item: ReviewQueueItem) => {
    toast({
      title: 'AI 초안 버튼 자리',
      description: `${item.field_label || item.field_path} 행 단위 AI report 생성은 다음 PR에서 연결합니다.`,
    });
  };

  const openManualReview = (item: ReviewQueueItem) => {
    toast({
      title: '직접 검토 대상',
      description: `${actionLabel(item.admin_action)} 액션은 아직 mock 상태입니다.`,
    });
  };

  if (isLoading) {
    return (
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <div className="space-y-4 p-16 text-center">
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-blue-500/20 border-t-blue-500" />
          <p className="text-xs font-bold uppercase tracking-widest text-slate-400">
            검토 큐 불러오는 중...
          </p>
        </div>
      </Card>
    );
  }

  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-row items-center justify-between border-b border-slate-50 p-8">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Table2 className="h-5 w-5 text-blue-600" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              관리자 Review Queue
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            제출 이후 생성된 필드 단위 검토 항목을 표 형태로 확인합니다.
          </p>
        </div>
        <Badge variant="outline" className="rounded-full border-blue-100 bg-blue-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-blue-600">
          {items.length} open items
        </Badge>
      </CardHeader>

      {(showInspectionData || isError) && (
        <div className="border-b border-amber-100 bg-amber-50 px-8 py-3 text-xs font-bold text-amber-800">
          {isError
            ? '백엔드 큐 API 접근이 막혀 샘플 큐를 표시합니다. 관리자 계정 또는 PR1 API 상태를 확인하세요.'
            : '검수용 샘플 큐를 함께 표시합니다.'}
        </div>
      )}

      <CardContent className="p-0">
        <Table>
          <TableHeader className="bg-slate-50/30">
            <TableRow className="border-none hover:bg-transparent">
              <TableHead className="px-8 py-5 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">제출</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">필드 / 원본값</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">SL 상태</TableHead>
              <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">후보 / 신호</TableHead>
              <TableHead className="text-right text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">점수</TableHead>
              <TableHead className="pr-8 text-right text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">관리자 액션</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="px-8 py-16 text-center text-sm font-bold text-slate-400">
                  아직 열린 review item이 없습니다.
                </TableCell>
              </TableRow>
            ) : (
              items.map((item) => {
                const meta = DECISION_META[item.decision] || {
                  label: item.decision,
                  icon: Search,
                  className: 'border-slate-100 bg-slate-50 text-slate-600',
                };
                const DecisionIcon = meta.icon;

                return (
                  <TableRow key={`${item.review_item_id || item.sub_id}-${item.field_path}-${item.raw_value}`} className="border-b border-slate-50 last:border-none hover:bg-slate-50/50">
                    <TableCell className="px-8 py-6 text-sm font-black text-slate-900">
                      <span className="mr-1 text-slate-300">#</span>
                      {(item.sub_id || 0).toString().padStart(5, '0')}
                    </TableCell>
                    <TableCell className="max-w-[260px]">
                      <div className="text-xs font-black uppercase tracking-widest text-slate-400">
                        {item.field_label || item.field_path}
                      </div>
                      <div className="mt-1 truncate text-sm font-bold text-slate-900" title={String(item.raw_value)}>
                        {String(item.raw_value)}
                      </div>
                      <div className="mt-1 text-[11px] font-medium text-slate-400">
                        engine: {item.engine}
                      </div>
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline" className={`gap-1.5 rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-wider ${meta.className}`}>
                        <DecisionIcon className="h-3 w-3 stroke-[3]" />
                        {meta.label}
                      </Badge>
                    </TableCell>
                    <TableCell className="max-w-[320px]">
                      <div className="truncate text-sm font-bold text-slate-700" title={candidateSummary(item)}>
                        {candidateSummary(item)}
                      </div>
                      {item.rfi_template_draft && (
                        <div className="mt-1 truncate text-[11px] font-medium text-amber-600" title={item.rfi_template_draft}>
                          {item.rfi_template_draft}
                        </div>
                      )}
                    </TableCell>
                    <TableCell className="text-right text-sm font-black text-slate-900">
                      {formatConfidence(item.confidence)}
                    </TableCell>
                    <TableCell className="pr-8">
                      <div className="flex justify-end gap-2">
                        <Button
                          type="button"
                          variant="outline"
                          className="h-10 rounded-xl px-3 text-[11px] font-black uppercase tracking-widest"
                          onClick={() => explainNextPr(item)}
                        >
                          <Bot className="h-3.5 w-3.5" />
                          AI 초안
                        </Button>
                        <Button
                          type="button"
                          className="h-10 rounded-xl bg-slate-900 px-4 text-[11px] font-black uppercase tracking-widest"
                          onClick={() => openManualReview(item)}
                        >
                          {actionLabel(item.admin_action)}
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
