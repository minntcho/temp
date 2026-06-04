'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import {
  BarChart3,
  GitCompareArrows,
  LineChart,
  LogOut,
  ShieldCheck,
  Table2,
  User as UserIcon,
  Zap,
} from 'lucide-react';
import { useAuth } from '@/components/auth/AuthProvider';
import { resolveDashboardRedirect, userHasCapability } from '@/components/auth/authModel';
import PcfForm from '@/components/dashboard/PcfForm';
import GovernanceDashboard from '@/components/dashboard/GovernanceDashboard';
import ReviewQueuePanel from '@/components/dashboard/ReviewQueuePanel';
import ReviewQueueSummaryPanel from '@/components/dashboard/ReviewQueueSummaryPanel';
import TransformationDashboard from '@/components/dashboard/TransformationDashboard';
import AnomalyReviewQueuePanel from '@/components/dashboard/AnomalyReviewQueuePanel';
import InjectionWorkflowPanel from '@/components/dashboard/InjectionWorkflowPanel';
import { DashboardCard } from '@/components/dashboard/DashboardCard';
import { EmissionChart } from '@/components/dashboard/EmissionChart';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import apiClient from '@/lib/api';
import { isDashboardInspectionModeEnabled } from '@/components/dashboard/dashboardMode';
import {
  AgentDraft,
  ReviewQueueViewItem,
  getReviewItemKey,
  toLegacyReviewQueueViewItem,
} from '@/components/dashboard/reviewQueueModel';
import {
  INITIAL_INJECTION_WORKFLOW_STATE,
  advanceInjectionWorkflow,
  buildInjectedAnomalyCandidates,
  buildInjectedAnalysisComparisons,
  buildInjectedReviewQueueItems,
  buildInjectionEmissionSeries,
  buildLatestInjectedReviewEventMap,
  appendInjectedReviewEvent,
  filterInjectedReviewEvents,
  keepLatestInjectionBatches,
  resetInjectionWorkflow,
  type InjectedReviewAction,
  type InjectionReviewEvent,
} from '@/components/dashboard/injectionWorkflowModel';

export default function DashboardPage() {
  const { user, logout, isReady } = useAuth();
  const router = useRouter();
  const inspectionMode = isDashboardInspectionModeEnabled({
    NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE: process.env.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE,
  });
  const [activeTab, setActiveTab] = useState(inspectionMode ? 'reviewQueue' : 'governance');
  const [revisionMonth, setRevisionMonth] = useState<string | undefined>();
  const [agentDraftsByItemKey, setAgentDraftsByItemKey] = useState<Record<string, AgentDraft>>({});
  const [injectionWorkflow, setInjectionWorkflow] = useState(INITIAL_INJECTION_WORKFLOW_STATE);
  const [injectionRetentionCount, setInjectionRetentionCount] = useState(0);
  const [focusedReviewItemKey, setFocusedReviewItemKey] = useState<string | undefined>();
  const [focusedAnomalyCandidateId, setFocusedAnomalyCandidateId] = useState<string | undefined>();
  const [injectedReviewEvents, setInjectedReviewEvents] = useState<InjectionReviewEvent[]>([]);
  const injectedReviewEventsByQueueItemId = useMemo(
    () => buildLatestInjectedReviewEventMap(injectedReviewEvents),
    [injectedReviewEvents],
  );
  const injectedReviewItems = useMemo(
    () => buildInjectedReviewQueueItems(injectionWorkflow).map(toLegacyReviewQueueViewItem),
    [injectionWorkflow],
  );
  const injectedAnomalyCandidates = useMemo(
    () => buildInjectedAnomalyCandidates(injectionWorkflow),
    [injectionWorkflow],
  );
  const injectedAnalysisComparisons = useMemo(
    () => buildInjectedAnalysisComparisons(injectionWorkflow, injectedReviewEventsByQueueItemId),
    [injectedReviewEventsByQueueItemId, injectionWorkflow],
  );
  const emissionSeries = useMemo(
    () => buildInjectionEmissionSeries(injectionWorkflow, injectedReviewEventsByQueueItemId),
    [injectedReviewEventsByQueueItemId, injectionWorkflow],
  );
  const displayUser = user ?? (inspectionMode
    ? { email: 'inspection@local', tier_level: 0, company_id: 0 }
    : null);
  const canReadGovernance = inspectionMode || userHasCapability(user, 'pcf.dashboard.read');
  const canReadReviewQueue = inspectionMode || userHasCapability(user, 'analysis_review.queue.read');
  const canReadTransformation = inspectionMode || userHasCapability(user, 'analysis_review.comparison.read');
  const canReadAnomalies = inspectionMode || userHasCapability(user, 'anomaly.candidate.list');
  const canSubmitPcf = inspectionMode || userHasCapability(user, 'pcf_submission.submit');

  useEffect(() => {
    const target = resolveDashboardRedirect({ user, isReady, inspectionMode });
    if (target) {
      router.replace(target);
    }
  }, [user, isReady, inspectionMode, router]);

  useEffect(() => {
    const availableTabs = [
      canReadGovernance ? 'governance' : null,
      canReadReviewQueue ? 'reviewQueue' : null,
      canReadTransformation ? 'transformation' : null,
      canReadAnomalies ? 'anomalyReview' : null,
      canSubmitPcf ? 'submission' : null,
    ].filter((tab): tab is string => !!tab);

    if (availableTabs.length > 0 && !availableTabs.includes(activeTab)) {
      setActiveTab(availableTabs[0]);
    }
  }, [
    activeTab,
    canReadAnomalies,
    canReadGovernance,
    canReadReviewQueue,
    canReadTransformation,
    canSubmitPcf,
  ]);

  const openRevisionForm = (month: string) => {
    setRevisionMonth(month);
    setActiveTab('submission');
  };

  const handleAgentDraftCreated = (item: ReviewQueueViewItem, draft: AgentDraft) => {
    setAgentDraftsByItemKey((current) => ({
      ...current,
      [getReviewItemKey(item)]: draft,
    }));
    setActiveTab('transformation');
  };

  const handleInjectBatch = () => {
    setInjectionWorkflow((current) => {
      const next = advanceInjectionWorkflow(current);
      setInjectionRetentionCount(next.appliedBatches.length);
      return next;
    });
  };

  const handleResetInjectionWorkflow = () => {
    setInjectionWorkflow((current) => resetInjectionWorkflow(current));
    setInjectionRetentionCount(0);
    setInjectedReviewEvents([]);
    setFocusedReviewItemKey(undefined);
    setFocusedAnomalyCandidateId(undefined);
  };

  const handleApplyInjectionRetention = () => {
    setInjectionWorkflow((current) => {
      const next = keepLatestInjectionBatches(current, injectionRetentionCount);
      setInjectionRetentionCount(next.appliedBatches.length);
      setInjectedReviewEvents((events) => filterInjectedReviewEvents(next, events));
      return next;
    });
    setFocusedReviewItemKey(undefined);
    setFocusedAnomalyCandidateId(undefined);
  };

  const handleOpenInjectedReviewQueue = () => {
    setFocusedReviewItemKey(injectedReviewItems.at(-1)?.source_queue_item_id);
    setActiveTab('reviewQueue');
  };

  const handleOpenInjectedAnomalyReview = () => {
    setFocusedAnomalyCandidateId(injectedAnomalyCandidates.at(-1)?.candidate_id);
    setActiveTab('anomalyReview');
  };

  const handleInjectedReviewAction = (queueItemId: string, action: InjectedReviewAction) => {
    setInjectedReviewEvents((current) =>
      appendInjectedReviewEvent(injectionWorkflow, current, queueItemId, action),
    );
  };

  const { data: rollup, isLoading: isRollupLoading } = useQuery({
    queryKey: ['rollup', 1],
    queryFn: async () => {
      const response = await apiClient.get('/api/pcf/rollup/1');
      return response.data;
    },
    enabled: !!displayUser && canReadGovernance,
  });

  if (!displayUser) {
    return <div className="p-10 text-center font-medium text-slate-500 font-sans">인증 세션 확인 중...</div>;
  }

  return (
    <div className="min-h-screen bg-slate-50 font-sans">
      <div className="mx-auto max-w-[1440px] px-8 py-8">
        <header className="sticky top-6 z-40 mb-10 flex items-center justify-between rounded-[24px] border border-white/50 bg-white/70 p-6 shadow-subtle backdrop-blur-xl">
          <div className="flex items-center gap-5">
            <div className="flex h-14 w-14 items-center justify-center rounded-[18px] bg-slate-900 text-white shadow-2xl shadow-slate-200">
              <UserIcon className="h-7 w-7" />
            </div>
            <div>
              <h1 className="text-2xl font-black tracking-tighter text-slate-900">{displayUser.email}</h1>
              <div className="mt-1 flex items-center gap-3">
                <span className="rounded-full bg-blue-600 px-2 py-0.5 text-[10px] font-black uppercase tracking-widest text-white">
                  Tier-{displayUser.tier_level}
                </span>
                <p className="text-[11px] font-black uppercase tracking-[0.2em] text-slate-400">
                  공급망 탄소 관리 콘솔
                </p>
              </div>
            </div>
          </div>
          <Button variant="ghost" onClick={logout} className="rounded-xl text-xs font-bold uppercase tracking-widest text-slate-400 transition-all hover:bg-red-50 hover:text-red-500">
            <LogOut className="mr-2 h-4 w-4" />
            로그아웃
          </Button>
        </header>

        <div className="space-y-10">
          {canReadReviewQueue && (
            <ReviewQueueSummaryPanel
              showInspectionData={inspectionMode}
              agentDraftsByItemKey={agentDraftsByItemKey}
              extraItems={injectedReviewItems}
            />
          )}

          {canReadReviewQueue && (
            <InjectionWorkflowPanel
              state={injectionWorkflow}
              retentionCount={injectionRetentionCount}
              onInjectBatch={handleInjectBatch}
              onRetentionCountChange={setInjectionRetentionCount}
              onApplyRetention={handleApplyInjectionRetention}
              onResetWorkflow={handleResetInjectionWorkflow}
              onOpenReviewQueue={handleOpenInjectedReviewQueue}
              onOpenAnomalyReview={handleOpenInjectedAnomalyReview}
            />
          )}

          <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
            <div className="mb-8 flex items-center justify-between gap-6">
              <TabsList className="rounded-[20px] border border-slate-200/50 bg-slate-200/40 p-1.5 backdrop-blur-sm">
                {canReadGovernance && (
                  <TabsTrigger value="governance" className="rounded-[14px] px-8 py-3 text-[11px] font-black uppercase tracking-widest transition-all data-[state=active]:bg-white data-[state=active]:text-slate-900 data-[state=active]:shadow-lg">
                  거버넌스 원장
                  </TabsTrigger>
                )}
                {canReadReviewQueue && (
                  <TabsTrigger value="reviewQueue" className="rounded-[14px] px-8 py-3 text-[11px] font-black uppercase tracking-widest transition-all data-[state=active]:bg-white data-[state=active]:text-slate-900 data-[state=active]:shadow-lg">
                  <Table2 className="mr-2 h-3.5 w-3.5" />
                  검토 큐
                  </TabsTrigger>
                )}
                {canReadTransformation && (
                  <TabsTrigger value="transformation" className="rounded-[14px] px-8 py-3 text-[11px] font-black uppercase tracking-widest transition-all data-[state=active]:bg-white data-[state=active]:text-slate-900 data-[state=active]:shadow-lg">
                  <GitCompareArrows className="mr-2 h-3.5 w-3.5" />
                  변환 대시보드
                  </TabsTrigger>
                )}
                {canReadAnomalies && (
                  <TabsTrigger value="anomalyReview" className="rounded-[14px] px-8 py-3 text-[11px] font-black uppercase tracking-widest transition-all data-[state=active]:bg-white data-[state=active]:text-slate-900 data-[state=active]:shadow-lg">
                  <LineChart className="mr-2 h-3.5 w-3.5" />
                  이상치 검토
                  </TabsTrigger>
                )}
                {canSubmitPcf && (
                  <TabsTrigger value="submission" className="rounded-[14px] px-8 py-3 text-[11px] font-black uppercase tracking-widest transition-all data-[state=active]:bg-white data-[state=active]:text-slate-900 data-[state=active]:shadow-lg">
                  데이터 제출
                  </TabsTrigger>
                )}
              </TabsList>

              <div className="flex items-center gap-2 rounded-full border border-blue-100/50 bg-blue-50/50 px-4 py-2">
                <Zap className="h-3.5 w-3.5 fill-blue-500 text-blue-500" />
                <span className="text-[10px] font-black uppercase leading-none tracking-widest text-blue-600">
                  {inspectionMode ? '검사용 전체 표시 모드' : '시스템 상태: 정상'}
                </span>
              </div>
            </div>

            {canReadGovernance && (
              <TabsContent value="governance" className="mt-0 outline-none ring-0 focus-visible:outline-none">
                <GovernanceDashboard onOpenRevision={openRevisionForm} showInspectionData={inspectionMode} />
              </TabsContent>
            )}

            {canReadReviewQueue && (
              <TabsContent value="reviewQueue" className="mt-0 outline-none ring-0 focus-visible:outline-none">
                <ReviewQueuePanel
                  showInspectionData={inspectionMode}
                  agentDraftsByItemKey={agentDraftsByItemKey}
                  extraItems={injectedReviewItems}
                  focusItemKey={focusedReviewItemKey}
                  reviewEventsByItemKey={injectedReviewEventsByQueueItemId}
                  onAgentDraftCreated={handleAgentDraftCreated}
                  onInjectedReviewAction={handleInjectedReviewAction}
                  onOpenTransformation={() => setActiveTab('transformation')}
                />
              </TabsContent>
            )}

            {canReadTransformation && (
              <TabsContent value="transformation" className="mt-0 outline-none ring-0 focus-visible:outline-none">
                <TransformationDashboard
                  showInspectionData={inspectionMode}
                  agentDraftsByItemKey={agentDraftsByItemKey}
                  extraItems={injectedReviewItems}
                  extraComparisons={injectedAnalysisComparisons}
                  reviewEvents={injectedReviewEvents}
                  onBackToQueue={() => setActiveTab('reviewQueue')}
                />
              </TabsContent>
            )}

            {canReadAnomalies && (
              <TabsContent value="anomalyReview" className="mt-0 outline-none ring-0 focus-visible:outline-none">
                <AnomalyReviewQueuePanel
                  showInspectionData={inspectionMode}
                  extraCandidates={injectedAnomalyCandidates}
                  focusCandidateId={focusedAnomalyCandidateId}
                  reviewEventsByQueueItemId={injectedReviewEventsByQueueItemId}
                  onInjectedReviewAction={handleInjectedReviewAction}
                />
              </TabsContent>
            )}

            {canSubmitPcf && (
              <TabsContent value="submission" className="mt-0 outline-none ring-0 focus-visible:outline-none">
                <PcfForm initialMonth={revisionMonth} />
              </TabsContent>
            )}
          </Tabs>

          <section className="space-y-4">
            <div>
              <h2 className="text-sm font-black uppercase tracking-[0.16em] text-slate-400">
                참고 탄소 지표
              </h2>
              <p className="mt-1 text-sm font-medium text-slate-400">
                검토 작업 뒤에서 확인하는 보조 지표입니다.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
              <div className="lg:col-span-2">
                <EmissionChart series={emissionSeries} />
              </div>
              <div className="grid grid-cols-1 gap-6">
                <DashboardCard
                  title="공급망 누적 탄소발자국(PCF)"
                  value={rollup?.total_rollup_tco2eq || 0}
                  unit="tCO2eq"
                  icon={<BarChart3 className="h-5 w-5" />}
                  trend={{ value: 2.4, isUp: false }}
                  description="최근 30일 누적 합계"
                  isLoading={isRollupLoading}
                  className="h-full border-none bg-white"
                />
                <DashboardCard
                  title="데이터 무결성 점수"
                  value={98.5}
                  unit="%"
                  icon={<ShieldCheck className="h-5 w-5" />}
                  description="Rule-DB 준수율"
                  className="h-full border-none bg-white"
                />
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
