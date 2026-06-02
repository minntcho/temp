'use client';

import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import {
  AlertCircle,
  CheckCircle2,
  EyeOff,
  FileText,
  Info,
  Lock,
  ShieldAlert,
} from 'lucide-react';
import apiClient from '@/lib/api';
import { useAuth } from '@/components/auth/AuthProvider';
import { userHasCapability } from '@/components/auth/authModel';
import { resolveVisibleGovernanceSubmissions } from '@/components/dashboard/governanceDashboardModel';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip';
import { useToast } from '@/hooks/use-toast';

interface GovernanceDashboardProps {
  onOpenRevision?: (month: string) => void;
  showInspectionData?: boolean;
}

const STATUS_MAP: Record<
  string,
  {
    label: string;
    variant: 'default' | 'secondary' | 'destructive' | 'outline';
    icon: any;
    color: string;
  }
> = {
  SUBMITTED: {
    label: '제출됨',
    variant: 'secondary',
    icon: AlertCircle,
    color: 'text-blue-500 bg-blue-50',
  },
  ACCEPTED: {
    label: '승인됨',
    variant: 'default',
    icon: CheckCircle2,
    color: 'text-green-600 bg-green-50',
  },
  RFI_REQUESTED: {
    label: '보완요청',
    variant: 'destructive',
    icon: ShieldAlert,
    color: 'text-amber-600 bg-amber-50',
  },
  DRAFT: {
    label: '초안',
    variant: 'outline',
    icon: AlertCircle,
    color: 'text-slate-400 bg-slate-50',
  },
};

const DEMO_SUBMISSIONS = [
  {
    __demo: true,
    sub_id: 9001,
    reporting_month: '2024-03',
    workflow_status: 'SUBMITTED',
    rfi_reason: null,
    total_tco2eq: 12.48,
    activities: [
      { normalized_material: 'Aluminum Sheet', total_power: 42.5 },
      { normalized_material: 'Copper Foil', total_power: 18.2 },
    ],
  },
  {
    __demo: true,
    sub_id: 9002,
    reporting_month: '2024-04',
    workflow_status: 'ACCEPTED',
    rfi_reason: null,
    total_tco2eq: 9.37,
    activities: [{ normalized_material: 'Battery Cell', total_power: 31.4 }],
  },
  {
    __demo: true,
    sub_id: 9003,
    reporting_month: '2024-05',
    workflow_status: 'RFI_REQUESTED',
    rfi_reason: '소재명과 전력 사용량 산정 근거를 보완해 주세요.',
    total_tco2eq: 0,
    activities: [{ normalized_material: 'UNKNOWN', total_power: 0 }],
  },
  {
    __demo: true,
    sub_id: 9004,
    reporting_month: '2024-06',
    workflow_status: 'DRAFT',
    rfi_reason: null,
    total_tco2eq: 3.12,
    activities: [{ normalized_material: 'Natural Graphite', total_power: 7.6 }],
  },
];

export default function GovernanceDashboard({ onOpenRevision, showInspectionData = false }: GovernanceDashboardProps) {
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [rejectTarget, setRejectTarget] = useState<any | null>(null);
  const [rejectReason, setRejectReason] = useState('');
  const [rfiReviewTarget, setRfiReviewTarget] = useState<any | null>(null);

  const { data: submissions, isLoading } = useQuery({
    queryKey: ['submissions'],
    queryFn: async () => {
      const response = await apiClient.get('/api/pcf/dashboard');
      return response.data;
    },
  });

  const approveMutation = useMutation({
    mutationFn: (subId: number) => apiClient.post(`/api/governance/approve/${subId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['submissions'] });
      toast({ title: '승인 완료', description: '제출 데이터가 최종 승인되었습니다.' });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: ({ subId, reason }: { subId: number; reason: string }) =>
      apiClient.post(`/api/governance/reject/${subId}`, { reason }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['submissions'] });
      setRejectTarget(null);
      setRejectReason('');
      toast({
        title: '보완 요청 전송',
        description: '협력사 화면에서 사유를 확인하고 재작성할 수 있습니다.',
      });
    },
    onError: (error: any) => {
      toast({
        variant: 'destructive',
        title: '반려 실패',
        description: error.response?.data?.detail || '보완 요청 처리 중 문제가 발생했습니다.',
      });
    },
  });

  const { visibleSubmissions, isUsingDemoRows } = resolveVisibleGovernanceSubmissions({
    submissions,
    demoSubmissions: DEMO_SUBMISSIONS,
    showInspectionData,
  });
  const canActAsBuyer =
    showInspectionData ||
    userHasCapability(user, 'governance.submission.approve') ||
    userHasCapability(user, 'governance.submission.reject');
  const canActAsSupplier = showInspectionData || userHasCapability(user, 'pcf_submission.submit');

  const approveSubmission = (sub: any) => {
    if (sub.__demo) {
      toast({
        title: '샘플 행입니다',
        description: '화면 확인용 데이터라 서버 승인 요청은 보내지 않습니다.',
      });
      return;
    }
    approveMutation.mutate(sub.sub_id);
  };

  const submitReject = () => {
    if (!rejectTarget) return;
    if (rejectTarget.__demo) {
      toast({
        title: '샘플 행입니다',
        description: '반려 다이얼로그 확인용 데이터라 서버 요청은 보내지 않습니다.',
      });
      setRejectTarget(null);
      setRejectReason('');
      return;
    }
    rejectMutation.mutate({ subId: rejectTarget.sub_id, reason: rejectReason });
  };

  const openRevisionForm = () => {
    if (!rfiReviewTarget?.reporting_month) return;
    onOpenRevision?.(rfiReviewTarget.reporting_month);
    setRfiReviewTarget(null);
  };

  if (isLoading) {
    return (
      <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <div className="space-y-4 p-16 text-center">
          <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-blue-500/20 border-t-blue-500" />
          <p className="animate-pulse text-xs font-bold uppercase tracking-widest text-slate-400">
            거버넌스 원장 동기화 중...
          </p>
        </div>
      </Card>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <TooltipProvider>
        <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
          <CardHeader className="flex flex-row items-center justify-between border-b border-slate-50 p-8">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <FileText className="h-5 w-5 text-blue-600" />
                <CardTitle className="text-[22px] font-black tracking-tight text-slate-900">
                  공급망 거버넌스 원장
                </CardTitle>
              </div>
              <p className="text-[13px] font-medium leading-relaxed text-slate-400">
                제출, 승인, 보완 요청 상태를 확인하고 필요한 후속 작업으로 이동합니다.
              </p>
            </div>
            <Badge variant="outline" className="gap-2 rounded-full border-blue-100 bg-blue-50/50 px-4 py-1.5 text-[10px] font-black uppercase tracking-widest text-blue-600">
              <ShieldAlert className="h-3.5 w-3.5" />
              {showInspectionData ? '검수용 전체 표시' : user?.tier_level === 0 ? 'Buyer 검토 모드' : 'Supplier 조회 모드'}
            </Badge>
          </CardHeader>

          {(showInspectionData || isUsingDemoRows) && (
            <div className="border-b border-amber-100 bg-amber-50 px-8 py-3 text-xs font-bold text-amber-800">
              검수용 전체 표시: 권한별 숨김을 풀고, DB 데이터가 비어 있으면 상태별 샘플 행을 표시합니다.
            </div>
          )}

          <CardContent className="p-0">
            <Table>
              <TableHeader className="bg-slate-50/30">
                <TableRow className="border-none hover:bg-transparent">
                  <TableHead className="px-8 py-5 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">참조 ID</TableHead>
                  <TableHead className="text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">워크플로우</TableHead>
                  <TableHead className="text-right text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">월 / 배출량</TableHead>
                  <TableHead className="pl-12 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">EDC 인사이트</TableHead>
                  <TableHead className="pr-8 text-right text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">관리</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {visibleSubmissions.map((sub: any, index: number) => {
                  const status = STATUS_MAP[sub.workflow_status] || STATUS_MAP.DRAFT;
                  const StatusIcon = status.icon;

                  return (
                    <motion.tr
                      key={sub.sub_id}
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: index * 0.05, duration: 0.4 }}
                      className="group border-b border-slate-50 transition-all duration-200 last:border-none hover:bg-slate-50/50"
                    >
                      <TableCell className="px-8 py-7 text-sm font-black text-slate-900">
                        <span className="mr-1 text-slate-300">#</span>
                        {sub.sub_id.toString().padStart(5, '0')}
                      </TableCell>
                      <TableCell>
                        <Badge variant={status.variant} className={`gap-1.5 rounded-lg border-none px-3 py-1 text-[10px] font-black uppercase tracking-wider shadow-sm ${status.color}`}>
                          <StatusIcon className="h-3 w-3 stroke-[3]" />
                          {status.label}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right text-[17px] font-black tracking-tight text-slate-900">
                        <div className="text-[11px] font-bold text-slate-400">{sub.reporting_month}</div>
                        {Number(sub.total_tco2eq || 0).toLocaleString()}{' '}
                        <span className="ml-0.5 text-[10px] font-black uppercase text-slate-300">
                          tCO2eq
                        </span>
                      </TableCell>
                      <TableCell className="pl-12">
                        <div className="flex flex-col gap-2">
                          {canActAsBuyer && (
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <div className="edc-mask flex w-fit cursor-help items-center gap-2 rounded-xl border border-slate-100 px-4 py-2.5 transition-colors group-hover:border-blue-100">
                                  <EyeOff className="h-4 w-4 text-slate-300 transition-colors group-hover:text-blue-400" />
                                  <span className="text-[10px] font-black uppercase tracking-widest text-slate-400 transition-colors group-hover:text-blue-500">
                                    기밀 데이터
                                  </span>
                                </div>
                              </TooltipTrigger>
                              <TooltipContent className="rounded-xl border-none bg-slate-900 p-3 text-white shadow-2xl">
                                <div className="flex max-w-[240px] items-start gap-3">
                                  <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-blue-400" />
                                  <p className="text-[11px] leading-relaxed text-slate-300">
                                    하위 협력사의 민감 공정 데이터는 보호를 위해 마스킹 처리됩니다.
                                  </p>
                                </div>
                              </TooltipContent>
                            </Tooltip>
                          )}
                          {canActAsSupplier && (
                            <div className="flex flex-wrap gap-2">
                              {(sub.activities || []).map((act: any, idx: number) => (
                                <Badge key={idx} variant="outline" className="rounded-md border-slate-100 bg-white px-2 py-0.5 text-[10px] font-bold text-slate-500">
                                  {act.normalized_material}: {act.total_power}MWh
                                </Badge>
                              ))}
                            </div>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className="pr-8 text-right">
                        {canActAsBuyer && sub.workflow_status === 'SUBMITTED' ? (
                          <div className="flex justify-end gap-2">
                            <Button
                              className="h-10 rounded-xl bg-slate-900 px-6 text-[11px] font-black uppercase tracking-widest shadow-xl shadow-slate-200 transition-all hover:bg-blue-700 hover:shadow-blue-200"
                              onClick={() => approveSubmission(sub)}
                              disabled={approveMutation.isPending}
                            >
                              최종 승인
                            </Button>
                            <Button
                              variant="ghost"
                              className="h-10 rounded-xl px-4 text-[11px] font-black uppercase tracking-widest text-red-500 hover:bg-red-50 hover:text-red-600"
                              onClick={() => {
                                setRejectTarget(sub);
                                setRejectReason(sub.rfi_reason || '');
                              }}
                            >
                              반려
                            </Button>
                          </div>
                        ) : sub.workflow_status === 'ACCEPTED' ? (
                          <div className="ml-auto flex w-fit items-center justify-end gap-2 rounded-xl border border-blue-100/50 bg-blue-50/50 px-4 py-2 text-blue-600 shadow-inner">
                            <Lock className="h-3.5 w-3.5" />
                            <span className="text-[10px] font-black uppercase tracking-widest">감사 로그 잠김</span>
                          </div>
                        ) : sub.workflow_status === 'RFI_REQUESTED' ? (
                          <div className="flex justify-end gap-2">
                            {canActAsBuyer && (
                              <div className="flex w-fit items-center justify-end gap-1.5 rounded-xl bg-amber-50 px-4 py-2 text-amber-600">
                                <ShieldAlert className="h-3.5 w-3.5" />
                                <span className="text-[10px] font-black uppercase tracking-widest">보완 대기</span>
                              </div>
                            )}
                            {canActAsSupplier && (
                              <Button
                                type="button"
                                variant="outline"
                                className="h-10 rounded-xl border-amber-200 bg-amber-50 px-4 text-[11px] font-black uppercase tracking-widest text-amber-700 hover:bg-amber-100"
                                onClick={() => setRfiReviewTarget(sub)}
                              >
                                <ShieldAlert className="h-3.5 w-3.5" />
                                보완요청 확인
                              </Button>
                            )}
                          </div>
                        ) : (
                          <div className="flex items-center justify-end gap-1.5 text-slate-300">
                            <Info className="h-3.5 w-3.5" />
                            <span className="text-[10px] font-black uppercase italic tracking-widest">공급사 작업 대기</span>
                          </div>
                        )}
                      </TableCell>
                    </motion.tr>
                  );
                })}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </TooltipProvider>

      <Dialog open={!!rejectTarget} onOpenChange={(open) => !open && setRejectTarget(null)}>
        <DialogContent className="sm:max-w-[520px]">
          <DialogHeader>
            <DialogTitle>보완 요청 사유</DialogTitle>
            <DialogDescription>
              협력사 화면에 표시될 반려 사유를 입력하세요.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="rounded-lg bg-slate-50 px-3 py-2 text-sm font-medium text-slate-600">
              대상 제출건: #{rejectTarget?.sub_id?.toString().padStart(5, '0')}
            </div>
            <textarea
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              className="min-h-[140px] w-full resize-none rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2"
              placeholder="예: 원자재명과 전력 사용량 산정 근거를 보완해 주세요."
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRejectTarget(null)}>
              취소
            </Button>
            <Button
              variant="destructive"
              onClick={submitReject}
              disabled={!rejectReason.trim() || rejectMutation.isPending}
            >
              보완 요청 보내기
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={!!rfiReviewTarget} onOpenChange={(open) => !open && setRfiReviewTarget(null)}>
        <DialogContent className="sm:max-w-[540px]">
          <DialogHeader>
            <DialogTitle>보완 요청 사유</DialogTitle>
            <DialogDescription>
              원청사 검토자가 남긴 사유를 확인한 뒤 데이터 제출 화면에서 재작성하세요.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="rounded-lg bg-slate-50 px-3 py-2 text-sm font-medium text-slate-600">
              대상 월: {rfiReviewTarget?.reporting_month || '-'} / 제출건 #{rfiReviewTarget?.sub_id?.toString().padStart(5, '0')}
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900">
              {rfiReviewTarget?.rfi_reason || '등록된 보완 요청 사유가 없습니다.'}
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRfiReviewTarget(null)}>
              닫기
            </Button>
            <Button onClick={openRevisionForm} disabled={!rfiReviewTarget?.reporting_month}>
              재작성하러 이동
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </motion.div>
  );
}
