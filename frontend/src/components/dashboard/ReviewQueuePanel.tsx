'use client';

import React from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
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
import {
  AgentDraft,
  AiAssistReviewState,
  DEMO_X_RESOLUTION_PACKETS_BY_TASK_ID,
  ReviewQueueItem,
  XResolutionPacket,
  XResolutionTask,
  actionLabel,
  buildAiAssistReviewState,
  buildMockAgentDraft,
  candidateSummary,
  findXResolutionTaskForReviewItem,
  formatConfidence,
  getAiAssistButtonLabel,
  getReviewItemKey,
  getXResolutionAssistPurpose,
  isAiAssistRequestable,
  resolveReviewQueueItems,
  resolveXResolutionTasks,
} from './reviewQueueModel';
import type {
  InjectedReviewAction,
  InjectionReviewEvent,
} from './injectionWorkflowModel';

interface ReviewQueuePanelProps {
  showInspectionData?: boolean;
  agentDraftsByItemKey?: Record<string, AgentDraft>;
  extraItems?: ReviewQueueItem[];
  focusItemKey?: string;
  reviewEventsByItemKey?: Record<string, InjectionReviewEvent>;
  onAgentDraftCreated?: (item: ReviewQueueItem, draft: AgentDraft) => void;
  onInjectedReviewAction?: (queueItemId: string, action: InjectedReviewAction) => void;
  onOpenTransformation?: () => void;
}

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
  valid_by_rule: {
    label: '규칙 통과',
    icon: CheckCircle2,
    className: 'border-slate-100 bg-slate-50 text-slate-600',
  },
};

export default function ReviewQueuePanel({
  showInspectionData = false,
  agentDraftsByItemKey = {},
  extraItems = [],
  focusItemKey,
  reviewEventsByItemKey = {},
  onAgentDraftCreated,
  onInjectedReviewAction,
  onOpenTransformation,
}: ReviewQueuePanelProps) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const { data, isLoading, isError } = useQuery({
    queryKey: ['reviewQueue'],
    queryFn: async () => {
      const response = await apiClient.get('/api/governance/review-queue');
      return response.data.items as ReviewQueueItem[];
    },
    retry: false,
  });
  const { data: apiXResolutionTasks, isError: isXResolutionTaskError } = useQuery({
    queryKey: ['xResolutionTasks'],
    queryFn: async () => {
      const response = await apiClient.get('/api/x-resolution/tasks', {
        params: { review_status: 'pending' },
      });
      return response.data.items as XResolutionTask[];
    },
    retry: false,
  });
  const xResolutionTaskResolution = resolveXResolutionTasks({
    apiItems: apiXResolutionTasks,
    isError: isXResolutionTaskError,
    showInspectionData,
  });
  const xResolutionTasks = xResolutionTaskResolution.items;
  const packetFetchTasks = React.useMemo(
    () =>
      xResolutionTaskResolution.source === 'api'
        ? xResolutionTasks.filter((task) => !['not_requested', 'skipped_with_reason'].includes(task.ai_request_status))
        : [],
    [xResolutionTaskResolution.source, xResolutionTasks],
  );
  const { data: apiXResolutionPacketsByTaskId = {}, isError: isXResolutionPacketError } = useQuery({
    queryKey: [
      'xResolutionTaskPackets',
      packetFetchTasks.map((task) => `${task.synthetic_bundle_id}:${task.task_id}:${task.ai_request_status}`).join('|'),
    ],
    queryFn: async () => {
      const entries = await Promise.all(
        packetFetchTasks.map(async (task) => {
          const response = await apiClient.get(`/api/x-resolution/tasks/${task.task_id}/packet`, {
            params: { bundle_id: task.synthetic_bundle_id },
          });
          return [task.task_id, response.data as XResolutionPacket] as const;
        }),
      );
      return Object.fromEntries(entries) as Record<string, XResolutionPacket>;
    },
    enabled: packetFetchTasks.length > 0,
    retry: false,
  });
  const xResolutionPacketsByTaskId =
    xResolutionTaskResolution.source === 'demo' || (isXResolutionPacketError && showInspectionData)
      ? DEMO_X_RESOLUTION_PACKETS_BY_TASK_ID
      : apiXResolutionPacketsByTaskId;
  const aiAssistRequest = useMutation({
    mutationFn: async (task: XResolutionTask) => {
      const response = await apiClient.post(
        `/api/x-resolution/tasks/${task.task_id}/ai-assist-requests`,
        { purpose: getXResolutionAssistPurpose(task) },
        { params: { bundle_id: task.synthetic_bundle_id } },
      );
      return response.data;
    },
    onSuccess: (_result, task) => {
      queryClient.invalidateQueries({ queryKey: ['xResolutionTasks'] });
      queryClient.invalidateQueries({ queryKey: ['xResolutionTaskPackets'] });
      toast({
        title: 'AI assist requested',
        description: `${task.task_id} was queued as an auditable AI assist request.`,
      });
    },
    onError: () => {
      toast({
        title: 'AI assist request failed',
        description: 'The request could not be queued. Please retry from the review queue.',
        variant: 'destructive',
      });
    },
  });

  const { items, source } = resolveReviewQueueItems({
    apiItems: data,
    isError,
    showInspectionData,
  });
  const displayItems = [...items, ...extraItems];
  const draftCount = Object.keys(agentDraftsByItemKey).length;

  const createAgentDraft = (item: ReviewQueueItem) => {
    const draft = buildMockAgentDraft(item);
    onAgentDraftCreated?.(item, draft);

    toast({
      title: 'AI 검토 초안 생성됨',
      description: `${item.field_label || item.field_path} 항목의 raw 데이터와 변환 후보를 비교한 mock 초안을 만들었습니다.`,
    });
  };

  const requestAiAssist = (task: XResolutionTask) => {
    aiAssistRequest.mutate(task);
  };

  const openManualReview = (item: ReviewQueueItem) => {
    if (item.source_queue_item_id && onInjectedReviewAction) {
      const action = defaultInjectedAction(item);
      onInjectedReviewAction(item.source_queue_item_id, action);

      toast({
        title: 'Injected review applied',
        description: `${item.source_queue_item_id} ${action} decision was recorded as a local review event.`,
      });
      return;
    }

    toast({
      title: '관리자 직접 검토',
      description: `${actionLabel(item.admin_action)} 액션은 아직 mock 상태입니다. 최종 확정 권한은 관리자에게 남겨둡니다.`,
    });
  };

  if (isLoading && extraItems.length === 0) {
    return (
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <div className="space-y-4 p-16 text-center">
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-blue-500/20 border-t-blue-500" />
          <p className="text-xs font-bold uppercase tracking-widest text-slate-400">
            검토 큐를 불러오는 중...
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
            <Table2 className="h-5 w-5 text-blue-600" />
            <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
              관리자 Review Queue
            </CardTitle>
          </div>
          <p className="text-[13px] font-medium leading-relaxed text-slate-400">
            제출 이후 생성된 필드 단위 검사 항목을 표 형태로 확인합니다.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className="rounded-full border-blue-100 bg-blue-50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-blue-600">
            {displayItems.length} open items
            {extraItems.length > 0 ? ` / +${extraItems.length} injected` : ''}
          </Badge>
          <Button
            type="button"
            variant="outline"
            className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest"
            onClick={onOpenTransformation}
          >
            변환 대시보드
            {draftCount > 0 ? ` ${draftCount}` : ''}
          </Button>
        </div>
      </CardHeader>

      {(source === 'demo' || isError) && (
        <div className="border-b border-amber-100 bg-amber-50 px-8 py-3 text-xs font-bold text-amber-800">
          {isError
            ? '백엔드 API 접근이 막혀 샘플 데이터를 표시합니다. API 또는 관리자 계정 상태를 확인하세요.'
            : '실제 API 데이터가 비어 있어 검수용 샘플 데이터를 표시합니다.'}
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
            {displayItems.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="px-8 py-16 text-center text-sm font-bold text-slate-400">
                  아직 열린 review item이 없습니다.
                </TableCell>
              </TableRow>
            ) : (
              displayItems.map((item) => {
                const itemKey = getReviewItemKey(item);
                const draft = agentDraftsByItemKey[itemKey];
                const isFocused = focusItemKey === itemKey;
                const reviewEvent = reviewEventsByItemKey[itemKey];
                const xResolutionTask = findXResolutionTaskForReviewItem(item, xResolutionTasks);
                const xResolutionPacket = xResolutionTask
                  ? xResolutionPacketsByTaskId[xResolutionTask.task_id]
                  : undefined;
                const aiAssistReviewState = buildAiAssistReviewState(xResolutionTask, xResolutionPacket);
                const canRequestAiAssist = isAiAssistRequestable(xResolutionTask);
                const meta = DECISION_META[item.decision] || {
                  label: item.decision,
                  icon: Search,
                  className: 'border-slate-100 bg-slate-50 text-slate-600',
                };
                const DecisionIcon = meta.icon;

                return (
                  <TableRow
                    key={itemKey}
                    className={`border-b border-slate-50 last:border-none ${isFocused ? 'bg-blue-50/70' : 'hover:bg-slate-50/50'}`}
                  >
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
                      <div className="flex flex-col items-start gap-2">
                        <Badge variant="outline" className={`gap-1.5 rounded-lg px-3 py-1 text-[10px] font-black uppercase tracking-wider ${meta.className}`}>
                          <DecisionIcon className="h-3 w-3 stroke-[3]" />
                          {meta.label}
                        </Badge>
                        {draft && (
                          <Badge variant="outline" className="rounded-lg border-indigo-100 bg-indigo-50 px-3 py-1 text-[10px] font-black uppercase tracking-wider text-indigo-700">
                            AI 작성됨
                          </Badge>
                        )}
                        {reviewEvent && (
                          <Badge variant="outline" className="rounded-lg border-emerald-100 bg-emerald-50 px-3 py-1 text-[10px] font-black uppercase tracking-wider text-emerald-700">
                            {reviewEvent.review_status}
                          </Badge>
                        )}
                        {xResolutionTask && (
                          <Badge variant="outline" className="rounded-lg border-indigo-100 bg-indigo-50 px-3 py-1 text-[10px] font-black uppercase tracking-wider text-indigo-700">
                            {xResolutionTask.task_id} / {xResolutionTask.ai_request_status}
                          </Badge>
                        )}
                      </div>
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
                      {aiAssistReviewState && (
                        <AiAssistReviewPanel state={aiAssistReviewState} />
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
                          disabled={!!xResolutionTask && (!canRequestAiAssist || aiAssistRequest.isPending)}
                          onClick={() => {
                            if (xResolutionTask) {
                              requestAiAssist(xResolutionTask);
                              return;
                            }
                            createAgentDraft(item);
                          }}
                        >
                          <Bot className="h-3.5 w-3.5" />
                          {getAiAssistButtonLabel(xResolutionTask)}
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

function defaultInjectedAction(item: ReviewQueueItem): InjectedReviewAction {
  if (item.source_item_type === 'PROXY_REVIEW') return 'ACCEPT_PROXY';
  if (item.admin_action === 'request_evidence') return 'REQUEST_EVIDENCE';
  if (item.source_item_type === 'ANOMALY_REVIEW') return 'CONFIRM';
  return 'CONFIRM';
}

const AI_REVIEW_TONE_CLASS: Record<AiAssistReviewState['tone'], string> = {
  slate: 'border-slate-200 bg-slate-50 text-slate-600',
  indigo: 'border-indigo-100 bg-indigo-50 text-indigo-700',
  emerald: 'border-emerald-100 bg-emerald-50 text-emerald-700',
  amber: 'border-amber-100 bg-amber-50 text-amber-700',
  red: 'border-red-100 bg-red-50 text-red-700',
};

function AiAssistReviewPanel({ state }: { state: AiAssistReviewState }) {
  const result = state.result;
  const findings = (result?.evidence_backed_findings || []).slice(0, 2).map(formatFinding);

  return (
    <div className={`mt-3 rounded-xl border p-3 ${AI_REVIEW_TONE_CLASS[state.tone]}`}>
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-1.5 text-[10px] font-black uppercase tracking-widest">
          <Bot className="h-3.5 w-3.5" />
          AI assist
        </div>
        <span className="shrink-0 text-[10px] font-black uppercase tracking-wider">
          {state.statusLabel}
        </span>
      </div>
      <div className="mt-1 truncate text-[11px] font-semibold opacity-80" title={state.requestLabel}>
        {state.requestLabel}
      </div>

      {result && (
        <div className="mt-3 space-y-2 text-[11px] leading-relaxed">
          <div className="font-black uppercase tracking-wider">
            {formatRecommendedAction(result.recommended_action)}
          </div>
          {findings.length > 0 && (
            <div className="space-y-1">
              {findings.map((finding) => (
                <div key={finding} className="line-clamp-2 font-medium" title={finding}>
                  {finding}
                </div>
              ))}
            </div>
          )}
          {result.missing_information.length > 0 && (
            <div className="truncate font-semibold" title={result.missing_information.join(', ')}>
              Missing: {result.missing_information.join(', ')}
            </div>
          )}
          {result.rfi_draft && (
            <div className="line-clamp-2 font-medium" title={result.rfi_draft}>
              RFI: {result.rfi_draft}
            </div>
          )}
          {result.warnings[0] && (
            <div className="line-clamp-2 font-semibold opacity-80" title={result.warnings[0]}>
              {result.warnings[0]}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function formatRecommendedAction(action: string) {
  return action.replace(/_/g, ' ');
}

function formatFinding(finding: Record<string, unknown>) {
  const text = String(finding.finding || finding.summary || finding.text || JSON.stringify(finding));
  const evidenceId = finding.evidence_id ? ` (${String(finding.evidence_id)})` : '';
  return `${text}${evidenceId}`;
}
