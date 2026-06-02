'use client';

import React, { useState, useMemo } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Cell,
  PieChart,
  Pie
} from 'recharts';
import { 
  Send, 
  Activity,
  ArrowDownRight,
  ShieldCheck,
  FileCheck,
  Clock,
  Plus,
  AlertTriangle,
  CheckCircle2,
  Download,
  Bell,
  Info,
  Zap,
  Cpu,
  RefreshCw
} from 'lucide-react';
import { motion } from 'framer-motion';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/components/ui/use-toast';
import { Tooltip as UITooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

const COLORS = ['#0047BB', '#8B5CF6', '#00C3FF', '#F59E0B', '#10B981'];

type TrendDatum = {
  name: string;
  internal?: number;
  supply?: number;
  plantA?: number;
  plantB?: number;
};

/**
 * [RE-ARCH VERSION] 
 * 3열 레이아웃 유지 + 하단 우측 AI Autonomous Control Tower 탑재
 */
export default function SupplierAdvancedDashboard({ tierLevel = 1 }: { tierLevel: number }) {
  const { toast } = useToast();
  const [timeRange, setTimeRange] = useState<'monthly' | 'yearly'>('monthly');

  // 데이터셋 정의
  const tier1Mock = {
    monthly: [
      { name: '1월', internal: 4200, supply: 6800 },
      { name: '2월', internal: 3800, supply: 7200 },
      { name: '3월', internal: 4500, supply: 7500 },
      { name: '4월', internal: 4100, supply: 7100 },
      { name: '5월', internal: 3900, supply: 8200 },
      { name: '6월', internal: 4300, supply: 7900 },
    ],
    yearly: [
      { name: '2023년', internal: 48000, supply: 82000 },
      { name: '2024년', internal: 51000, supply: 89000 },
      { name: '2025년 (Est)', internal: 53000, supply: 94000 },
    ],
    submissionStatus: [
      { name: '검토 대기', value: 45 },
      { name: '승인 완료', value: 35 },
      { name: '보완 요청', value: 20 },
    ],
    supplierHotspots: [
      { name: '스틸 프레임', value: 50 },
      { name: '알루미늄 케이스', value: 30 },
      { name: '기타 협력사', value: 20 },
    ]
  };

  const tier2Mock = {
    monthly: [
      { name: '1월', plantA: 2100, plantB: 1800 },
      { name: '2월', plantA: 2300, plantB: 1700 },
      { name: '3월', plantA: 2000, plantB: 1900 },
      { name: '4월', plantA: 2400, plantB: 2100 },
      { name: '5월', plantA: 2200, plantB: 1850 },
      { name: '6월', plantA: 2500, plantB: 2050 },
    ],
    yearly: [
      { name: '2023년', plantA: 24000, plantB: 21000 },
      { name: '2024년', plantA: 26000, plantB: 23000 },
      { name: '2025년', plantA: 28000, plantB: 25000 },
    ],
    energySourceMix: [
      { name: '전력 (Electricity)', value: 65 },
      { name: 'LNG (Scope 1)', value: 35 },
    ],
    processHotspots: [
      { name: '조립 공정', value: 55 },
      { name: '열처리 공정', value: 30 },
      { name: '물류/운송', value: 15 },
    ]
  };

  const currentChartData = useMemo<TrendDatum[]>(() => {
    if (tierLevel === 1) return timeRange === 'monthly' ? tier1Mock.monthly : tier1Mock.yearly;
    return timeRange === 'monthly' ? tier2Mock.monthly : tier2Mock.yearly;
  }, [tierLevel, timeRange]);

  const handleRemind = (name: string) => {
    toast({ title: "독촉 알림 발송 완료", description: `${name} 담당자에게 푸시 메시지가 전송되었습니다.` });
  };

  const handleExport = () => {
    toast({ title: "표준 양식 추출 시작", description: "L-Energy 표준 CBAM/PCF 데이터 셋을 다운로드합니다." });
  };

  const handleAiAction = () => {
    toast({
      title: "AI 추천 액션 실행",
      description: "Frame Co. 담당자에게 소명 요청 및 데이터 보완(RFI) 메시지가 즉시 발송되었습니다.",
      variant: "default",
    });
  };

  return (
    <div className="space-y-8 pb-16 p-6 lg:p-12 bg-slate-50 min-h-screen">
      
      {/* HEADER SECTION */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div className="flex items-center gap-6">
          <div className="p-4 bg-blue-700 rounded-[22px] text-white shadow-xl">
            <Activity className="w-8 h-8" />
          </div>
          <div>
            <h1 className="text-[34px] font-black text-slate-950 tracking-tighter leading-none mb-1.5">
              {tierLevel === 1 ? "공급망 통합 거버넌스 관제소 (Tier-1)" : "탄소 배출량 실사 대응 센터 (Tier-2)"}
            </h1>
            <p className="text-[14px] text-slate-500 font-bold tracking-tight">
              {tierLevel === 1 ? "하위 협력사 데이터 승인 및 상위 원청 제출 데이터 관리" : "원청사 제출용 PCF 데이터 관리 및 보완 요청 실시간 모니터링"}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-4">
          <motion.button 
            whileTap={{ scale: 0.97 }}
            onClick={handleExport}
            className="border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 rounded-full px-6 h-12 text-xs font-black flex items-center gap-2 shadow-sm transition-all"
          >
            <Download className="w-4 h-4" />
            L-Energy 제출용 양식 내보내기
          </motion.button>
          <Button className="bg-slate-950 hover:bg-black text-white rounded-full px-10 h-12 text-xs font-black flex items-center gap-3 shadow-2xl transition-all border-b-4 border-slate-700 active:border-b-0">
            {tierLevel === 1 ? <><Send className="w-4 h-4" />하위 벤더 결재 관리</> : <><Plus className="w-4 h-4" />활동 데이터 신규 입력</>}
          </Button>
        </div>
      </div>

      {/* UPPER GRID */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        {/* Main Bar Chart */}
        <Card className="lg:col-span-2 border-none shadow-subtle rounded-[3rem] bg-white overflow-hidden border border-slate-100/50">
          <CardHeader className="flex flex-row items-center justify-between pb-2 px-10 pt-10">
            <div>
              <CardTitle className="text-[22px] font-black text-slate-950 tracking-tighter uppercase">
                {tierLevel === 1 ? "Emission Intelligence" : "Plant-wise Emission Trend"}
              </CardTitle>
              <p className="text-[12px] text-slate-400 font-black uppercase tracking-[0.25em] mt-1">Historical Performance Data</p>
            </div>
            <div className="flex bg-slate-100/80 p-1.5 rounded-[18px]">
              <button onClick={() => setTimeRange('monthly')} className={`px-6 py-2 rounded-[14px] text-[11px] font-black transition-all ${timeRange === 'monthly' ? 'bg-white shadow-sm text-blue-700' : 'text-slate-400 hover:text-slate-600'}`}>월별 분석</button>
              <button onClick={() => setTimeRange('yearly')} className={`px-6 py-2 rounded-[14px] text-[11px] font-black transition-all ${timeRange === 'yearly' ? 'bg-white shadow-sm text-blue-700' : 'text-slate-400 hover:text-slate-600'}`}>연도별 분석</button>
            </div>
          </CardHeader>
          <CardContent className="h-[400px] pt-12 px-8">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={currentChartData} margin={{ top: 10, right: 30, left: 20, bottom: 20 }} barGap={8}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fontSize: 12, fill: '#475569', fontWeight: 700 }} dy={15} />
                <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 12, fill: '#475569', fontWeight: 700 }} />
                <Tooltip cursor={{ fill: '#f8fafc' }} content={({ active, payload, label }: any) => {
                  if (active && payload && payload.length) {
                    return (
                      <div className="bg-white/95 backdrop-blur-xl p-6 shadow-2xl rounded-3xl border border-slate-100 ring-8 ring-slate-50/50">
                        <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest mb-4">{label} REPORT</p>
                        {payload.map((entry: any, i: number) => (
                          <div key={i} className="flex items-center justify-between gap-8 mb-2.5">
                            <div className="flex items-center gap-2.5">
                              <div className="w-2 h-2 rounded-full" style={{ backgroundColor: entry.color }} />
                              <span className="text-xs font-bold text-slate-700">{entry.name}</span>
                            </div>
                            <span className="text-xs font-black text-slate-950">{entry.value.toLocaleString()} tCO2eq</span>
                          </div>
                        ))}
                      </div>
                    );
                  }
                  return null;
                }} />
                <Legend iconType="circle" iconSize={10} wrapperStyle={{ paddingTop: '40px', fontSize: '12px', fontWeight: 900, textTransform: 'uppercase', letterSpacing: '0.2em' }} />
                {tierLevel === 1 ? (
                  <>
                    <Bar dataKey="internal" name="Internal" fill="#0047BB" radius={[4, 4, 0, 0]} barSize={timeRange === 'monthly' ? 28 : 55} />
                    <Bar dataKey="supply" name="Supply Chain" fill="#8B5CF6" radius={[4, 4, 0, 0]} barSize={timeRange === 'monthly' ? 28 : 55} />
                  </>
                ) : (
                  <>
                    <Bar dataKey="plantA" name="A-Plant" fill="#00C3FF" radius={[4, 4, 0, 0]} barSize={timeRange === 'monthly' ? 28 : 55} />
                    <Bar dataKey="plantB" name="B-Plant" fill="#8B5CF6" radius={[4, 4, 0, 0]} barSize={timeRange === 'monthly' ? 28 : 55} />
                  </>
                )}
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        {/* Action Widgets */}
        <Card className="border-none shadow-subtle rounded-[3rem] bg-white p-10 relative overflow-hidden border border-slate-100/50 flex flex-col h-full">
          <div className="flex items-center justify-between mb-8">
            <h3 className="text-[12px] font-black text-slate-500 uppercase tracking-[0.3em]">{tierLevel === 1 ? "Real-time Approvals" : "RFI Notification"}</h3>
            <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border ${tierLevel === 1 ? 'bg-blue-50 border-blue-200 text-blue-700' : 'bg-red-50 border-red-200 text-red-700'}`}>
              <Clock className="w-3.5 h-3.5" />
              <span className="text-[10px] font-black uppercase tracking-widest">{tierLevel === 1 ? "2 Pending" : "1 New"}</span>
            </div>
          </div>
          <div className="space-y-4 flex-1">
            {tierLevel === 1 ? (
              <>
                <div className="group p-5 bg-slate-50/70 rounded-[2rem] border border-slate-100 transition-all hover:bg-white hover:shadow-2xl hover:border-blue-200">
                  <div className="flex items-start justify-between gap-4 mb-3">
                    <div>
                      <p className="text-sm font-black text-slate-800 tracking-tight group-hover:text-blue-700 transition-colors">스틸프레임 (5월분)</p>
                      <p className="text-[11px] font-semibold text-slate-400 mt-1 uppercase">Tier-2 PCF 제출 검토</p>
                    </div>
                    <Badge className="bg-red-50 text-red-700 border-red-100 font-black text-[9px] px-2 py-0.5 rounded-md">🚨 D-Day</Badge>
                  </div>
                  <div className="flex justify-end pt-2 border-t border-slate-100">
                    <motion.button whileTap={{ scale: 0.95 }} onClick={() => handleRemind('스틸프레임')} className="bg-blue-50 text-blue-600 hover:bg-blue-100 font-black text-[9px] px-3 py-1.5 rounded-lg flex items-center gap-1.5">
                      <Bell className="w-3 h-3" /> 제출 독촉
                    </motion.button>
                  </div>
                </div>
                <div className="group p-5 bg-slate-50/70 rounded-[2rem] border border-slate-100 transition-all hover:bg-white hover:shadow-2xl hover:border-amber-200">
                  <div className="flex items-start justify-between gap-4 mb-3">
                    <div>
                      <p className="text-sm font-black text-slate-800 tracking-tight group-hover:text-amber-700 transition-colors">알루미늄케이스 (5월분)</p>
                      <p className="text-[11px] font-semibold text-slate-400 mt-1 uppercase">Tier-2 신규 데이터</p>
                    </div>
                    <Badge className="bg-amber-50 text-amber-700 border-amber-100 font-black text-[9px] px-2 py-0.5 rounded-md">검토 요망</Badge>
                  </div>
                  <div className="flex justify-end pt-2 border-t border-slate-100">
                    <motion.button whileTap={{ scale: 0.95 }} onClick={() => handleRemind('알루미늄케이스')} className="bg-blue-50 text-blue-600 hover:bg-blue-100 font-black text-[9px] px-3 py-1.5 rounded-lg flex items-center gap-1.5">
                      <Bell className="w-3 h-3" /> 제출 독촉
                    </motion.button>
                  </div>
                </div>
              </>
            ) : (
              <div className="group p-6 bg-red-50/60 rounded-[2.5rem] border border-red-200 shadow-sm relative overflow-hidden">
                <div className="flex items-center gap-3 mb-3">
                  <AlertTriangle className="w-5 h-5 text-red-600" />
                  <p className="text-sm font-black text-slate-800">전력 고지서 누락 보완</p>
                </div>
                <p className="text-[11px] font-semibold text-slate-400 mb-5">상위 Tier-1 • 증빙 자료 반려</p>
                <Button className="w-full bg-red-600 hover:bg-red-700 text-white font-black text-[11px] h-10 rounded-xl tracking-widest shadow-lg shadow-red-200">🚨 즉시 보완하기</Button>
              </div>
            )}
          </div>
          <div className="mt-8 text-center pt-6 border-t border-slate-50">
            <Button variant="ghost" className="text-[11px] font-black text-slate-400 hover:text-blue-600 uppercase tracking-widest">View All History</Button>
          </div>
        </Card>
      </div>

      {/* BOTTOM GRID (AI Control Tower Integration) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8 w-full">
        
        {/* Card 1: Energy Mix / Submission Status */}
        <Card className="border-none shadow-subtle rounded-[2.5rem] bg-white p-8 border border-slate-100/50 flex flex-col items-center h-[360px]">
          <h3 className="text-[12px] font-black text-slate-500 uppercase tracking-[0.35em] mb-4">
            {tierLevel === 1 ? "Submission Status" : "Energy Source Mix"}
          </h3>
          <div className="h-[180px] w-full relative flex items-center justify-center">
            <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none z-10">
              <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-0.5">Primary</span>
              <span className="text-[24px] font-black text-slate-950 tracking-tighter">
                {tierLevel === 1 ? "대기 45%" : "전력 65%"}
              </span>
            </div>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={tierLevel === 1 ? tier1Mock.submissionStatus : tier2Mock.energySourceMix} innerRadius={65} outerRadius={85} paddingAngle={4} dataKey="value" stroke="none">
                  {(tierLevel === 1 ? tier1Mock.submissionStatus : tier2Mock.energySourceMix).map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-6 flex flex-col w-full px-6 space-y-2">
            {(tierLevel === 1 ? tier1Mock.submissionStatus : tier2Mock.energySourceMix).map((item, i) => (
              <div key={i} className="flex items-center justify-between w-full py-1.5 border-b border-slate-50 last:border-none">
                <div className="flex items-center gap-2.5">
                  <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: COLORS[i] }} />
                  <span className="text-[12px] font-bold text-slate-600">{item.name}</span>
                </div>
                <span className="text-[13px] font-black text-slate-900 ml-auto">{item.value}%</span>
              </div>
            ))}
          </div>
        </Card>

        {/* Card 2: Hotspots */}
        <Card className="border-none shadow-subtle rounded-[2.5rem] bg-white p-8 border border-slate-100/50 flex flex-col items-center h-[360px]">
          <h3 className="text-[12px] font-black text-slate-500 uppercase tracking-[0.35em] mb-4">
            {tierLevel === 1 ? "Supplier Hotspots" : "Process Hotspots"}
          </h3>
          <div className="h-[180px] w-full relative flex items-center justify-center">
            <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none z-10">
              <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-0.5">Critical</span>
              <span className="text-[24px] font-black text-slate-950 tracking-tighter">
                {tierLevel === 1 ? "프레임 50%" : "조립 55%"}
              </span>
            </div>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={tierLevel === 1 ? tier1Mock.supplierHotspots : tier2Mock.processHotspots} innerRadius={65} outerRadius={85} paddingAngle={4} dataKey="value" stroke="none">
                  {(tierLevel === 1 ? tier1Mock.supplierHotspots : tier2Mock.processHotspots).map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-6 flex flex-col w-full px-6 space-y-2">
            {(tierLevel === 1 ? tier1Mock.supplierHotspots : tier2Mock.processHotspots).map((item, i) => (
              <div key={i} className="flex items-center justify-between w-full py-1.5 border-b border-slate-50 last:border-none">
                <div className="flex items-center gap-2.5">
                  <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: COLORS[i] }} />
                  <span className="text-[12px] font-bold text-slate-600">{item.name}</span>
                </div>
                <span className="text-[13px] font-black text-slate-900 ml-auto">{item.value}%</span>
              </div>
            ))}
          </div>
        </Card>

        {/* Card 3: AI Agent Autonomous Control Tower [전면 개편] */}
        <Card className="border-none shadow-subtle rounded-[2.5rem] bg-gradient-to-br from-[#001E62] via-[#0035A0] to-[#0047BB] p-8 text-white relative overflow-hidden group h-[360px] shadow-2xl shadow-blue-900/40">
          {/* Background Pulse Line Graphic */}
          <div className="absolute top-0 right-0 p-8 opacity-20 group-hover:scale-110 transition-transform duration-1000 pointer-events-none">
            <RefreshCw className="w-48 h-48 animate-spin-slow opacity-10" />
            <div className="absolute inset-0 flex items-center justify-center">
              <Activity className="w-24 h-24 text-blue-300 animate-pulse" />
            </div>
          </div>

          <div className="relative z-10 flex flex-col h-full justify-between">
            {/* 1. 상단: AI 에이전트 가동 상태 */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Cpu className="w-4 h-4 text-blue-300" />
                <span className="text-[11px] font-black uppercase tracking-[0.25em] text-blue-100 opacity-80">AI AGENT : AUTONOMOUS CONTROL</span>
              </div>
              <div className="flex items-center gap-1.5 bg-green-500/15 text-green-400 text-[10px] font-black px-2.5 py-1 rounded-full animate-pulse border border-green-500/20">
                <div className="w-1.5 h-1.5 bg-green-400 rounded-full shadow-[0_0_8px_rgba(74,222,128,0.8)]" />
                LIVE RUNNING
              </div>
            </div>

            {/* 2. 중단: 이상 징후 실시간 브리핑 */}
            <div className="bg-slate-950/40 backdrop-blur-xl rounded-2xl p-4 border border-white/10 shadow-2xl">
              <div className="flex items-center gap-2 mb-2">
                <AlertTriangle className="w-4 h-4 text-red-400" />
                <span className="text-[11px] font-black text-red-400 uppercase tracking-widest">🚨 Anomaly Detected</span>
              </div>
              <p className="text-[12.5px] leading-relaxed font-bold text-slate-100/90">
                <span className="text-blue-300">Frame Co.</span>의 5월분 Scope 1 활동 데이터가 과거 3개년 평균 대비 <span className="text-red-400 underline decoration-2 underline-offset-4">42% 급증</span>하여 조작 또는 오입력이 강력히 의심됩니다.
              </p>
            </div>

            {/* 3. 하단: 추천 액션 및 라이브 로그 */}
            <div className="space-y-4">
              <motion.button 
                whileTap={{ scale: 0.97 }}
                onClick={handleAiAction}
                className="w-full bg-white text-blue-900 hover:bg-blue-50 text-xs font-black h-11 rounded-xl flex items-center justify-center gap-2 shadow-[0_10px_20px_-5px_rgba(0,0,0,0.3)] transition-all"
              >
                <Zap className="w-4 h-4 fill-blue-900" />
                AI 추천: 보완 요청(RFI) 즉시 발송
              </motion.button>

              <div className="space-y-1.5 px-1">
                <div className="flex items-center gap-2 text-[10px] font-bold text-blue-200/60 transition-opacity">
                  <div className="w-1 h-1 bg-blue-400 rounded-full animate-ping" />
                  <span className="truncate">• [15:35] A-Plant 전력 고지서 OCR 매칭 및 검증 완료</span>
                </div>
                <div className="flex items-center gap-2 text-[10px] font-bold text-blue-200/60 transition-opacity">
                  <div className="w-1 h-1 bg-blue-400 rounded-full" />
                  <span className="truncate">• [15:01] 마감일 초과 업체 대상 2차 자동 독촉장 발송</span>
                </div>
              </div>
            </div>
          </div>
        </Card>
      </div>

      {/* FOOTER */}
      <div className="flex justify-end pr-10">
        <TooltipProvider>
          <UITooltip>
            <TooltipTrigger asChild>
              <div className="flex items-center gap-4 cursor-pointer bg-white px-8 py-4 rounded-full shadow-subtle border border-slate-200 transition-all hover:bg-slate-50 hover:shadow-xl">
                <Info className="w-5 h-5 text-slate-500" />
                <span className="text-[11px] font-black text-slate-600 uppercase tracking-[0.3em]">Governance & Compliance Center</span>
              </div>
            </TooltipTrigger>
            <TooltipContent side="top" align="end" className="bg-slate-950 text-white p-10 rounded-[3rem] border border-white/10 w-[420px] shadow-2xl">
              <div className="space-y-6">
                <p className="text-xs font-black text-blue-400 uppercase tracking-[0.35em] flex items-center gap-3 border-b border-white/10 pb-4">
                  <ShieldCheck className="w-5 h-5" /> Global ESG Protocol
                </p>
                <p className="text-[14px] leading-relaxed font-medium opacity-90 text-slate-300">
                  {tierLevel === 1 
                    ? "ISO 14067 기반의 공급망 실사 엔진을 통해 하위 협력사 데이터를 실시간 검증합니다." 
                    : "GHG Protocol을 준수하여 자사 사업장별 배출 데이터를 산정 및 상위 원청으로 제출합니다."}
                </p>
              </div>
            </TooltipContent>
          </UITooltip>
        </TooltipProvider>
      </div>
    </div>
  );
}
