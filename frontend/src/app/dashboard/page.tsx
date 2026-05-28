'use client';

import React, { useState } from 'react';
import { useAuth } from '@/components/auth/AuthProvider';
import PcfForm from '@/components/dashboard/PcfForm';
import GovernanceDashboard from '@/components/dashboard/GovernanceDashboard';
import ReviewQueuePanel from '@/components/dashboard/ReviewQueuePanel';
import { DashboardCard } from '@/components/dashboard/DashboardCard';
import { EmissionChart } from '@/components/dashboard/EmissionChart';
import { Button } from '@/components/ui/button';
import { LogOut, User as UserIcon, BarChart3, ShieldCheck, Zap } from 'lucide-react';
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useQuery } from '@tanstack/react-query';
import apiClient from '@/lib/api';

export default function DashboardPage() {
  const { user, logout } = useAuth();
  const inspectionMode = true;
  const [activeTab, setActiveTab] = useState(inspectionMode ? 'reviewQueue' : 'governance');
  const [revisionMonth, setRevisionMonth] = useState<string | undefined>();
  const displayUser = user ?? (inspectionMode
    ? { email: 'inspection@local', tier_level: 0, company_id: 0 }
    : null);

  const openRevisionForm = (month: string) => {
    setRevisionMonth(month);
    setActiveTab('submission');
  };

  // 롤업 데이터 조회 (카드용)
  const { data: rollup, isLoading: isRollupLoading } = useQuery({
    queryKey: ['rollup', 1],
    queryFn: async () => {
      const response = await apiClient.get('/api/pcf/rollup/1');
      return response.data;
    },
    enabled: !!displayUser
  });

  if (!displayUser) return <div className="p-10 text-center font-medium text-slate-500 font-sans">인증 세션 확인 중...</div>;

  return (
    <div className="bg-slate-50 min-h-screen font-sans">
      <div className="max-w-[1440px] mx-auto py-8 px-8">
        <header className="flex justify-between items-center mb-10 bg-white/70 backdrop-blur-xl p-6 rounded-[24px] shadow-subtle border border-white/50 sticky top-6 z-40">
          <div className="flex items-center gap-5">
            <div className="w-14 h-14 bg-slate-900 rounded-[18px] flex items-center justify-center text-white shadow-2xl shadow-slate-200">
              <UserIcon className="w-7 h-7" />
            </div>
            <div>
              <h1 className="text-2xl font-black text-slate-900 tracking-tighter">{displayUser.email}</h1>
              <div className="flex items-center gap-3 mt-1">
                <span className="text-[10px] font-black bg-blue-600 text-white px-2 py-0.5 rounded-full uppercase tracking-widest">
                  Tier-{displayUser.tier_level}
                </span>
                <p className="text-[11px] text-slate-400 font-black uppercase tracking-[0.2em]">
                  공급망 탄소 관리 콘솔
                </p>
              </div>
            </div>
          </div>
          <Button variant="ghost" onClick={logout} className="text-slate-400 hover:text-red-500 hover:bg-red-50 rounded-xl transition-all font-bold text-xs uppercase tracking-widest">
            <LogOut className="w-4 h-4 mr-2" />
            로그아웃
          </Button>
        </header>

        <div className="space-y-10">
          {/* Main Analytics Section */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div className="lg:col-span-2">
              <EmissionChart />
            </div>
            <div className="grid grid-cols-1 gap-6">
              <DashboardCard 
                title="공급망 누적 탄소발자국 (PCF)"
                value={rollup?.total_rollup_tco2eq || 0}
                unit="tCO2eq"
                icon={<BarChart3 className="w-5 h-5" />}
                trend={{ value: 2.4, isUp: false }}
                description="최근 30일 누적 합계"
                isLoading={isRollupLoading}
                className="bg-white border-none h-full"
              />
              <DashboardCard 
                title="데이터 무결성 점수"
                value={98.5}
                unit="%"
                icon={<ShieldCheck className="w-5 h-5" />}
                description="Rule-DB 준수율"
                className="bg-white border-none h-full"
              />
            </div>
          </div>

          <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
            <div className="flex items-center justify-between mb-8">
              <TabsList className="bg-slate-200/40 p-1.5 rounded-[20px] border border-slate-200/50 backdrop-blur-sm">
                <TabsTrigger value="governance" className="rounded-[14px] px-10 py-3 data-[state=active]:bg-white data-[state=active]:shadow-lg data-[state=active]:text-slate-900 font-black text-[11px] uppercase tracking-widest transition-all">
                  거버넌스 원장
                </TabsTrigger>
                <TabsTrigger value="reviewQueue" className="rounded-[14px] px-10 py-3 data-[state=active]:bg-white data-[state=active]:shadow-lg data-[state=active]:text-slate-900 font-black text-[11px] uppercase tracking-widest transition-all">
                  검토 큐
                </TabsTrigger>
                <TabsTrigger value="submission" className="rounded-[14px] px-10 py-3 data-[state=active]:bg-white data-[state=active]:shadow-lg data-[state=active]:text-slate-900 font-black text-[11px] uppercase tracking-widest transition-all">
                  데이터 제출
                </TabsTrigger>
              </TabsList>
              
              <div className="flex items-center gap-2 px-4 py-2 bg-blue-50/50 rounded-full border border-blue-100/50">
                <Zap className="w-3.5 h-3.5 text-blue-500 fill-blue-500" />
                <span className="text-[10px] font-black text-blue-600 uppercase tracking-widest leading-none">
                  {inspectionMode ? '검수용 전체 표시 모드' : '시스템 상태: 정상'}
                </span>
              </div>
            </div>
            
            <TabsContent value="governance" className="mt-0 focus-visible:outline-none ring-0 outline-none">
              <GovernanceDashboard onOpenRevision={openRevisionForm} showInspectionData={inspectionMode} />
            </TabsContent>

            <TabsContent value="reviewQueue" className="mt-0 focus-visible:outline-none ring-0 outline-none">
              <ReviewQueuePanel showInspectionData={inspectionMode} />
            </TabsContent>
            
            <TabsContent value="submission" className="mt-0 focus-visible:outline-none ring-0 outline-none">
              <PcfForm initialMonth={revisionMonth} />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </div>
  );
}
