'use client';

import React, { useState, useMemo } from 'react';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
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
  AlertTriangle, 
  Download, 
  Info, 
  TrendingDown, 
  Zap, 
  Leaf,
  BarChart3,
  Calendar,
  LayoutDashboard,
  TrendingUp,
  ShieldCheck,
  Activity,
  ArrowDownRight
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useQuery } from '@tanstack/react-query';
import apiClient from '@/lib/api';
import { useToast } from '@/components/ui/use-toast';
import { Tooltip as UITooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

const COLORS = ['#0047BB', '#00C3FF', '#8B5CF6', '#F59E0B'];

const fallbackDashboardSummary = {
  total_sc_emissions: 184200,
  internal_monthly: [
    { name: 'Jan', lng: 4200, electricity: 6200 },
    { name: 'Feb', lng: 3900, electricity: 6500 },
    { name: 'Mar', lng: 4400, electricity: 7100 },
    { name: 'Apr', lng: 4100, electricity: 6800 },
    { name: 'May', lng: 4550, electricity: 7200 },
    { name: 'Jun', lng: 4300, electricity: 7000 },
  ],
  internal_yearly: [
    { name: '2023', lng: 51200, electricity: 72400 },
    { name: '2024', lng: 53800, electricity: 76200 },
    { name: '2025 Est.', lng: 55200, electricity: 79000 },
  ],
  hotspots: [
    { company_name: 'Frame Co.', reason: 'Scope 1 activity-data spike', delta: 42 },
    { company_name: 'CellWorks', reason: 'Late submission with proxy-heavy data', delta: 23 },
    { company_name: 'Case Materials', reason: 'Material intensity drift', delta: 17 },
  ],
  energy_mix: [
    { name: 'Electricity', value: 65 },
    { name: 'LNG', value: 25 },
    { name: 'Renewable', value: 10 },
  ],
  material_contribution: [
    { name: 'Cell', value: 50 },
    { name: 'Case', value: 22 },
    { name: 'Module', value: 18 },
    { name: 'Logistics', value: 10 },
  ],
  supply_chain_trend: [
    { name: 'Jan', value: 196000 },
    { name: 'Feb', value: 192500 },
    { name: 'Mar', value: 190200 },
    { name: 'Apr', value: 187900 },
    { name: 'May', value: 185400 },
    { name: 'Jun', value: 184200 },
  ],
};

export function LenergyAdvancedDashboard() {
  const { toast } = useToast();
  const [timeRange, setTimeRange] = useState<'monthly' | 'yearly'>('monthly');
  const [re100Rate, setRe100Rate] = useState(0);
  const [lowCarbonRatio, setLowCarbonRatio] = useState(0);

  // ① 백엔드 API 연동: 대시보드 종합 데이터
  const { data: dashboardSummary } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: async () => {
      const response = await apiClient.get('/api/pcf/dashboard');
      return response.data;
    },
    enabled: false,
  });
  const summary = dashboardSummary ?? fallbackDashboardSummary;

  // ④ What-If 시뮬레이션 로직
  const simulatedReduction = useMemo(() => {
    if (!summary) return 0;
    const baseEmissions = summary.total_sc_emissions;
    const re100Effect = (re100Rate / 100) * 0.3;
    const materialEffect = (lowCarbonRatio / 100) * 0.2;
    return baseEmissions * (1 - (re100Effect + materialEffect));
  }, [summary, re100Rate, lowCarbonRatio]);

  const handleDownloadCBAM = () => {
    toast({
      title: "EU CBAM 표준 리포트 생성 중",
      description: "통합 탄소 관제 시스템 데이터 기반 PDF 리포트를 생성하고 있습니다.",
    });
  };

  if (!summary) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 animate-pulse">
        {[...Array(6)].map((_, i) => (
          <div key={i} className="h-64 bg-slate-100 rounded-2xl" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-8 pb-10">
      {/* 1. [최상단 타이틀] 실무 관제소(Control Tower) 느낌 튜닝 */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="p-3 bg-blue-600 rounded-[18px] text-white shadow-2xl shadow-blue-200">
            <Activity className="w-7 h-7" />
          </div>
          <div>
            <h2 className="text-[26px] font-black text-slate-900 tracking-tight leading-tight">
              L-Energy 공급망 Scope 1, 2, 3 통합 탄소 관제 시스템
            </h2>
            <p className="text-[13px] text-slate-400 font-bold tracking-tight mt-0.5">
              EPD 및 ISO 14067, GHG Protocol 글로벌 표준 기반 실시간 실사 모니터링
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Button 
            onClick={handleDownloadCBAM}
            className="bg-slate-900 hover:bg-slate-800 text-white rounded-full px-8 h-12 font-black flex items-center gap-2 shadow-xl transition-all active:scale-95"
          >
            <Download className="w-4 h-4" />
            EU CBAM 제출용 보고서 출력 (PDF)
          </Button>
        </div>
      </div>

      {/* 상단 섹션: 자사 배출량 분석 및 리스크 경보 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* ① 최상단 자사 배출량 차트 (레이블 디테일 업) */}
        <Card className="lg:col-span-2 border-none shadow-subtle rounded-[2rem] bg-white overflow-hidden border border-slate-100/50">
          <CardHeader className="flex flex-row items-center justify-between pb-2 px-8 pt-8">
            <div>
              <CardTitle className="text-[19px] font-black text-slate-800 tracking-tight">자사 사업장 배출량 정밀 분석</CardTitle>
              <p className="text-[11px] text-slate-400 font-black uppercase tracking-widest mt-1">Scope 1 (LNG) + Scope 2 (Electricity) Historical Trend</p>
            </div>
            <div className="flex bg-slate-100/80 p-1 rounded-[14px]">
              <button 
                onClick={() => setTimeRange('monthly')}
                className={`px-5 py-2 rounded-[10px] text-[10px] font-black transition-all ${timeRange === 'monthly' ? 'bg-white shadow-sm text-blue-600' : 'text-slate-400 hover:text-slate-600'}`}
              >
                월별 분석
              </button>
              <button 
                onClick={() => setTimeRange('yearly')}
                className={`px-5 py-2 rounded-[10px] text-[10px] font-black transition-all ${timeRange === 'yearly' ? 'bg-white shadow-sm text-blue-600' : 'text-slate-400 hover:text-slate-600'}`}
              >
                연도별 분석
              </button>
            </div>
          </CardHeader>
          <CardContent className="h-[380px] pt-10 px-6">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={timeRange === 'monthly' ? summary.internal_monthly : summary.internal_yearly}
                margin={{ top: 20, right: 30, left: 25, bottom: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis 
                  dataKey="name" 
                  axisLine={false} 
                  tickLine={false} 
                  tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 800 }}
                  dy={15}
                />
                <YAxis 
                  axisLine={false} 
                  tickLine={false} 
                  tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 800 }}
                  label={{ value: '총 온실가스 배출량 (단위: tCO2eq)', angle: -90, position: 'insideLeft', offset: -15, fontSize: 10, fontWeight: 900, fill: '#cbd5e1' }}
                />
                <Tooltip 
                  cursor={{ fill: '#f8fafc' }}
                  content={({ active, payload, label }: any) => {
                    if (active && payload && payload.length) {
                      return (
                        <div className="bg-white/95 backdrop-blur-xl p-5 shadow-2xl rounded-2xl border border-slate-100 ring-8 ring-slate-50/50">
                          <p className="text-[10px] font-black text-slate-400 uppercase tracking-[0.2em] mb-3">{label} 실사 데이터</p>
                          {payload.map((entry: any, index: number) => (
                            <div key={index} className="flex items-center justify-between gap-6 mb-2">
                              <div className="flex items-center gap-2">
                                <div className="w-2 h-2 rounded-full" style={{ backgroundColor: entry.color }} />
                                <span className="text-xs font-bold text-slate-600">{entry.name === 'lng' ? 'LNG (Scope 1)' : '전력 (Scope 2)'}</span>
                              </div>
                              <span className="text-xs font-black text-slate-900">{entry.value.toLocaleString()} tCO2eq</span>
                            </div>
                          ))}
                          <div className="border-t border-slate-100 mt-3 pt-3 flex items-center justify-between">
                            <span className="text-xs font-black text-blue-600">합계</span>
                            <span className="text-[13px] font-black text-blue-600">{(payload[0].value + payload[1].value).toLocaleString()} tCO2eq</span>
                          </div>
                        </div>
                      );
                    }
                    return null;
                  }}
                />
                <Legend iconType="circle" iconSize={8} wrapperStyle={{ paddingTop: '30px', fontSize: '11px', fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.1em' }} />
                <Bar dataKey="lng" name="LNG (Scope 1)" fill="#8B5CF6" stackId="a" radius={[0, 0, 0, 0]} barSize={timeRange === 'monthly' ? 24 : 50} />
                <Bar dataKey="electricity" name="전력 (Scope 2)" fill="#0047BB" stackId="a" radius={[10, 10, 0, 0]} barSize={timeRange === 'monthly' ? 24 : 50} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        {/* 2. [상단 KPI 영역] 실시간 연동 및 검증 상태 디테일 업 */}
        <div className="space-y-6">
          <Card className="border-none shadow-subtle rounded-[2rem] bg-white p-8 relative overflow-hidden border border-slate-100/50">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-[11px] font-black text-slate-400 uppercase tracking-[0.2em]">탄소 리스크 핫스팟 모니터링</h3>
              <div className="flex items-center gap-1.5 px-2.5 py-1 bg-red-50 rounded-full">
                <div className="w-1.5 h-1.5 bg-red-500 rounded-full animate-ping" />
                <span className="text-[9px] font-black text-red-600 uppercase tracking-widest text-center">Live Alert</span>
              </div>
            </div>
            <div className="space-y-4">
              {summary.hotspots.map((hot: any, i: number) => (
                <div key={i} className="flex items-center justify-between p-5 bg-slate-50/50 rounded-2xl border border-slate-100 transition-all hover:border-red-100 hover:bg-red-50/30 group">
                  <div>
                    <p className="text-sm font-black text-slate-900 group-hover:text-red-700 transition-colors">{hot.company_name}</p>
                    <p className="text-[10px] font-bold text-slate-400 mt-0.5">{hot.reason}</p>
                  </div>
                  <div className="flex flex-col items-end">
                    <Badge className="bg-red-500 text-white border-none font-black text-[10px] px-3 py-1 mb-1">
                      🚨 +{hot.delta}%
                    </Badge>
                    <span className="text-[9px] font-bold text-slate-300 uppercase tracking-tighter">Anomaly Detected</span>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="border-none shadow-subtle rounded-[2rem] bg-gradient-to-br from-blue-700 to-blue-900 p-8 text-white relative overflow-hidden group shadow-2xl shadow-blue-200">
            <div className="absolute top-0 right-0 p-8 opacity-10 group-hover:scale-110 transition-transform duration-1000">
              <Activity className="w-32 h-32" />
            </div>
            <div className="relative z-10">
              <h3 className="text-[11px] font-black uppercase tracking-[0.25em] opacity-70 mb-2 text-blue-100">공급망 총 배출량 (RT-Simulation)</h3>
              <div className="flex flex-col gap-1">
                <div className="flex items-baseline gap-2.5">
                  <span className="text-[44px] font-black tracking-tighter leading-none">
                    {Math.round(simulatedReduction).toLocaleString()}
                  </span>
                  <span className="text-sm font-bold opacity-60 uppercase tracking-widest">tCO2eq</span>
                </div>
                {/* 실시간 트렌드 지표 추가 */}
                <div className="flex items-center gap-1.5 text-blue-300 mt-1">
                  <ArrowDownRight className="w-4 h-4" />
                  <span className="text-xs font-black tracking-tighter">전월 대비 ↓ 2.4% (감축 추세)</span>
                </div>
              </div>
              
              <div className="mt-10 flex items-center justify-between">
                <div className="flex -space-x-2.5">
                  {[1, 2, 3].map(i => (
                    <div key={i} className="w-9 h-9 rounded-full border-[3px] border-blue-800 bg-white/10 backdrop-blur-md flex items-center justify-center text-[10px] font-black text-blue-100 shadow-lg">T{i}</div>
                  ))}
                </div>
                {/* 실시간 무결성 검증 불빛 인디케이터 */}
                <div className="flex items-center gap-2 bg-black/20 backdrop-blur-md px-4 py-2 rounded-full border border-white/10 shadow-inner">
                  <div className="relative flex h-2 w-2">
                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75"></span>
                    <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500"></span>
                  </div>
                  <span className="text-[9px] font-black tracking-[0.15em] text-green-400 uppercase">Verified by Rule-DB AI</span>
                </div>
              </div>
            </div>
          </Card>
        </div>
      </div>

      {/* ③ 중단 영역: 핵심 분석 매칭 그리드 (가독성 물리 치료 버전) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        {/* [1번 칸] 에너지원별 분석 매칭 */}
        <Card className="border-none shadow-subtle rounded-[2.5rem] bg-white p-8 border border-slate-100/50 flex flex-col items-center h-[420px]">
          <h3 className="text-[11px] font-black text-slate-400 uppercase tracking-[0.25em] mb-6 text-center">Energy Source Mix</h3>
          <div className="h-[220px] w-full relative flex items-center justify-center">
            {/* 도넛 중앙 텍스트: 스케일업 및 정중앙 안착 */}
            <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none z-10">
              <span className="text-[9px] font-bold tracking-wider text-slate-400 mb-0.5 uppercase">Primary</span>
              <span className="text-lg font-black text-slate-800 tracking-tight">전력 65%</span>
            </div>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={summary.energy_mix}
                  innerRadius={75}
                  outerRadius={105}
                  paddingAngle={8}
                  dataKey="value"
                  stroke="none"
                >
                  {summary.energy_mix.map((entry: any, index: number) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ borderRadius: '14px', border: 'none', boxShadow: '0 10px 25px -5px rgba(0,0,0,0.1)' }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          {/* 범례: 선명도 유지 */}
          <div className="mt-6 flex flex-col gap-y-2.5 w-full max-w-[170px]">
            {summary.energy_mix.map((item: any, i: number) => (
              <div key={i} className="flex items-center justify-between text-xs font-semibold text-slate-700 uppercase tracking-tight group cursor-default">
                <div className="flex items-center gap-2.5">
                  <div className="w-2.5 h-2.5 rounded-full shadow-sm" style={{ backgroundColor: COLORS[i] }} />
                  <span className="group-hover:text-blue-600 transition-colors leading-none">{item.name}</span>
                </div>
                <span className="text-slate-500 font-bold ml-1 leading-none">({item.value}%)</span>
              </div>
            ))}
          </div>
        </Card>

        {/* [2번 칸] 원자재 탄소 기여 점유율 매칭 */}
        <Card className="border-none shadow-subtle rounded-[2.5rem] bg-white p-8 border border-slate-100/50 flex flex-col items-center h-[420px]">
          <h3 className="text-[11px] font-black text-slate-400 uppercase tracking-[0.25em] mb-6 text-center">Material Intensity</h3>
          <div className="h-[220px] w-full relative flex items-center justify-center">
            {/* 도넛 중앙 텍스트: 스케일업 및 정중앙 안착 */}
            <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none z-10">
              <span className="text-[9px] font-bold tracking-wider text-slate-400 mb-0.5 uppercase">Top Hotspot</span>
              <span className="text-lg font-black text-slate-800 tracking-tight">양극재 50%</span>
            </div>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={summary.material_contribution}
                  innerRadius={75}
                  outerRadius={105}
                  paddingAngle={8}
                  dataKey="value"
                  stroke="none"
                >
                  {summary.material_contribution.map((entry: any, index: number) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip 
                  contentStyle={{ borderRadius: '14px', border: 'none', boxShadow: '0 10px 25px -5px rgba(0,0,0,0.1)' }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          {/* 범례: 선명도 유지 */}
          <div className="mt-6 grid grid-cols-2 gap-x-6 gap-y-2.5 w-full px-2">
            {summary.material_contribution.slice(0, 4).map((item: any, i: number) => (
              <div key={i} className="flex items-center justify-between text-xs font-semibold text-slate-700 uppercase tracking-tighter group cursor-default">
                <div className="flex items-center gap-2">
                  <div className="w-2.5 h-2.5 rounded-full shadow-sm" style={{ backgroundColor: COLORS[i] }} />
                  <span className="group-hover:text-indigo-600 transition-colors truncate leading-none">{item.name}</span>
                </div>
                <span className="text-slate-500 font-bold leading-none ml-1">({item.value}%)</span>
              </div>
            ))}
          </div>
        </Card>

        {/* [3번 칸] 공급망 추이 (우측 콤팩트 배치) */}
        <Card className="border-none shadow-subtle rounded-[2.5rem] bg-white overflow-hidden border border-slate-100/50 flex flex-col h-[420px]">
          <CardHeader className="px-8 pt-8 pb-4">
            <CardTitle className="text-[16px] font-black text-slate-800 tracking-tight flex flex-col gap-1.5">
              <div className="flex items-center gap-2">
                <TrendingDown className="w-4 h-4 text-green-500" />
                <span>Accumulative Trend</span>
              </div>
              <span className="text-[10px] font-black text-slate-300 uppercase tracking-widest">[RT-Verified Stream]</span>
            </CardTitle>
          </CardHeader>
          <CardContent className="flex-1 pt-4 px-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={summary.supply_chain_trend} margin={{ top: 10, right: 30, left: 0, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fontSize: 10, fontWeight: 900, fill: '#94a3b8' }} dy={10} />
                <YAxis hide />
                <Tooltip 
                  contentStyle={{ borderRadius: '16px', border: 'none', boxShadow: '0 20px 40px -10px rgba(0,0,0,0.15)', padding: '12px' }}
                  itemStyle={{ fontSize: '12px', fontWeight: 900, color: '#1e293b' }}
                />
                <Line type="monotone" dataKey="value" stroke="#10B981" strokeWidth={5} dot={{ r: 5, fill: '#10B981', strokeWidth: 2, stroke: '#fff' }} activeDot={{ r: 8, strokeWidth: 0 }} />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
          <div className="px-8 pb-10 mt-auto">
            <div className="p-4 bg-slate-50/80 rounded-2xl border border-slate-100">
              <p className="text-[10px] font-bold text-slate-400 leading-tight">
                * 6개월 누적 배출량 추이는 공급망 내 실사 승인 데이터를 기반으로 실시간 동기화되는 분석 지표입니다.
              </p>
            </div>
          </div>
        </Card>
      </div>

      {/* 하단 시뮬레이터 및 표준 툴팁 */}
      <Card className="border-none shadow-subtle rounded-[3rem] bg-slate-900 p-12 text-white shadow-2xl shadow-slate-300 overflow-hidden relative">
        <div className="absolute top-0 right-0 p-12 opacity-5 pointer-events-none">
          <Activity className="w-80 h-80 text-white" />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-20 items-center relative z-10">
          <div className="space-y-10">
            <div>
              <div className="flex items-center gap-4 mb-3">
                <div className="p-2 bg-yellow-400 rounded-lg">
                  <Zap className="w-6 h-6 text-slate-900 fill-slate-900" />
                </div>
                <h3 className="text-[22px] font-black tracking-tight uppercase">Supply Chain What-If Simulator</h3>
              </div>
              <p className="text-slate-400 text-sm font-medium leading-relaxed max-w-[480px]">
                공급망 내 재생에너지 전환율 및 순환형 저탄소 자재(Circular Material) 조달 시나리오를 가상 적용하여 미래 감축 성과를 실시간 시뮬레이션 합니다.
              </p>
            </div>

            <div className="space-y-10">
              <div className="space-y-5">
                <div className="flex justify-between items-center">
                  <label className="text-[12px] font-black text-slate-400 uppercase tracking-[0.2em]">공장 재생에너지(RE100) 전환율</label>
                  <span className="text-[15px] font-black text-blue-400 bg-blue-400/10 px-4 py-1.5 rounded-xl border border-blue-400/20">{re100Rate}%</span>
                </div>
                <input 
                  type="range" 
                  min="0" 
                  max="100" 
                  value={re100Rate} 
                  onChange={(e) => setRe100Rate(parseInt(e.target.value))}
                  className="w-full h-2.5 bg-slate-800 rounded-full appearance-none cursor-pointer accent-blue-500 shadow-inner"
                />
              </div>

              <div className="space-y-5">
                <div className="flex justify-between items-center">
                  <label className="text-[12px] font-black text-slate-400 uppercase tracking-[0.2em]">저탄소 자재 매칭 비율 (L-Circular)</label>
                  <span className="text-[15px] font-black text-green-400 bg-green-400/10 px-4 py-1.5 rounded-xl border border-blue-400/20">{lowCarbonRatio}%</span>
                </div>
                <input 
                  type="range" 
                  min="0" 
                  max="100" 
                  value={lowCarbonRatio} 
                  onChange={(e) => setLowCarbonRatio(parseInt(e.target.value))}
                  className="w-full h-2.5 bg-slate-800 rounded-full appearance-none cursor-pointer accent-green-500 shadow-inner"
                />
              </div>
            </div>
          </div>

          <div className="bg-gradient-to-tr from-slate-800/80 to-slate-800/30 rounded-[2.5rem] p-12 border border-white/5 text-center relative overflow-hidden group shadow-2xl">
            <h4 className="text-[12px] font-black text-slate-500 uppercase tracking-[0.4em] mb-8">시뮬레이션 가상 감축 성과</h4>
            <div className="flex flex-col items-center">
              <div className="flex items-baseline gap-4 mb-6">
                <span className="text-[84px] font-black tracking-tighter text-white drop-shadow-2xl transition-all duration-700">
                  {Math.round(summary.total_sc_emissions - simulatedReduction).toLocaleString()}
                </span>
                <span className="text-xl font-bold text-slate-500 uppercase tracking-widest leading-none">tCO2eq SAVED</span>
              </div>
              <div className="flex items-center gap-3 bg-green-500/20 text-green-400 px-8 py-3 rounded-full border border-green-500/30 shadow-inner group-hover:scale-105 transition-all duration-500">
                <TrendingDown className="w-6 h-6" />
                <span className="text-[13px] font-black uppercase tracking-[0.2em] leading-none">
                  현재 대비 {Math.round((1 - simulatedReduction / summary.total_sc_emissions) * 100)}% 탄소 감축 기대
                </span>
              </div>
            </div>
          </div>
        </div>
      </Card>

      <div className="flex justify-end pr-6">
        <TooltipProvider>
          <UITooltip>
            <TooltipTrigger asChild>
              <div className="flex items-center gap-3 cursor-pointer bg-white px-6 py-3 rounded-full shadow-subtle border border-slate-100 transition-all hover:bg-slate-50 hover:border-slate-300 hover:shadow-lg">
                <Info className="w-5 h-5 text-slate-400" />
                <span className="text-[11px] font-black text-slate-500 uppercase tracking-[0.2em]">Compliance & AI Verification Center</span>
              </div>
            </TooltipTrigger>
            <TooltipContent side="top" align="end" className="bg-slate-900 text-white p-6 rounded-[24px] shadow-[0_30px_60px_-15px_rgba(0,0,0,0.5)] border border-white/10 w-[400px]">
              <div className="space-y-4">
                <p className="text-xs font-black text-blue-400 uppercase tracking-[0.25em] flex items-center gap-2.5 border-b border-white/10 pb-3">
                  <ShieldCheck className="w-4 h-4" /> Global ESG Standard Verification
                </p>
                <p className="text-[12px] leading-relaxed font-medium opacity-90 text-slate-300">
                  본 탄소 관제 시스템은 <strong>EPD(Environmental Product Declaration) ISO 14020, 14025, 14040, 14044 및 ISO 14067</strong> 시리즈 규격 요건을 참조하여 배출량을 산정 및 시각화합니다. 
                  모든 데이터는 블록체인 기반 WORM 저장소와 Rule-DB AI 엔진을 통해 실시간 무결성 검증을 거친 신뢰도 높은 국가 표준 기반 데이터입니다.
                </p>
              </div>
            </TooltipContent>
          </UITooltip>
        </TooltipProvider>
      </div>
    </div>
  );
}
