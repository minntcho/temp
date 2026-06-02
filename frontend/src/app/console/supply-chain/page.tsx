'use client';

import React from 'react';
import { 
  Globe, 
  BarChart3, 
  Layers, 
  AlertTriangle, 
  Search, 
  ArrowRight,
  ChevronDown,
  Building2,
  Zap,
  Info
} from 'lucide-react';
import { cn } from '@/lib/utils';

// 1. 공급망 계층 구조 더미 데이터
const supplyChainNodes = [
  {
    id: 'root',
    name: 'LG Energy Solution',
    type: 'OEM',
    location: 'Ochang, KR',
    emissions: 45200.5,
    status: 'Operational',
    children: [
      {
        id: 't1-1',
        name: '알파메탈 주식회사',
        type: 'Tier-1',
        category: 'Aluminum Sheet',
        location: 'Ulsan, KR',
        emissions: 12500.4,
        status: 'Warning', // RFI 필요
        risk: 'High',
      },
      {
        id: 't1-2',
        name: '베타화학',
        type: 'Tier-1',
        category: 'Cathode Active Material',
        location: 'Pohang, KR',
        emissions: 8400.2,
        status: 'Operational',
        risk: 'Low',
      },
      {
        id: 't1-3',
        name: '감마정밀',
        type: 'Tier-1',
        category: 'Copper Foil',
        location: 'Cheongju, KR',
        emissions: 3200.8,
        status: 'Operational',
        risk: 'Medium',
      }
    ]
  }
];

export default function SupplyChainPage() {
  return (
    <div className="max-w-[1440px] mx-auto py-10 px-6 lg:px-10 space-y-10">
      
      {/* Header Section */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div>
          <h1 className="text-3xl font-black text-slate-900 tracking-tight flex items-center gap-3">
            <Globe className="text-emerald-500" size={32} />
            공급망 오버뷰
          </h1>
          <p className="text-slate-500 font-medium mt-2">
            전체 공급망의 탄소 배출 현황을 구조적으로 시각화하고 잠재적 탄소 리스크를 모니터링합니다.
          </p>
        </div>
        
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
            <input 
              type="text" 
              placeholder="공급사/제품명 검색..." 
              className="pl-10 pr-4 py-2.5 bg-white border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500/20 transition-all w-64"
            />
          </div>
          <button className="flex items-center gap-2 px-4 py-2.5 bg-slate-900 text-white text-xs font-black uppercase tracking-widest rounded-xl hover:bg-emerald-600 transition-all shadow-sm">
            보고서 내보내기
            <ArrowRight size={14} />
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white p-6 rounded-[24px] border border-slate-200 shadow-sm flex items-center gap-5">
          <div className="w-12 h-12 bg-emerald-50 rounded-2xl flex items-center justify-center text-emerald-600">
            <Layers size={24} />
          </div>
          <div>
            <p className="text-slate-400 text-[10px] font-black uppercase tracking-widest">Active Suppliers</p>
            <h3 className="text-2xl font-black text-slate-900">142 <span className="text-sm font-medium text-slate-400">개</span></h3>
          </div>
        </div>

        <div className="bg-white p-6 rounded-[24px] border border-slate-200 shadow-sm flex items-center gap-5">
          <div className="w-12 h-12 bg-blue-50 rounded-2xl flex items-center justify-center text-blue-600">
            <Zap size={24} />
          </div>
          <div>
            <p className="text-slate-400 text-[10px] font-black uppercase tracking-widest">Scope 3 Total</p>
            <h3 className="text-2xl font-black text-slate-900">68.4 <span className="text-sm font-medium text-slate-400">k tCO2e</span></h3>
          </div>
        </div>

        <div className="bg-white p-6 rounded-[24px] border border-slate-200 shadow-sm flex items-center gap-5">
          <div className="w-12 h-12 bg-amber-50 rounded-2xl flex items-center justify-center text-amber-600">
            <AlertTriangle size={24} />
          </div>
          <div>
            <p className="text-slate-400 text-[10px] font-black uppercase tracking-widest">High Risk Nodes</p>
            <h3 className="text-2xl font-black text-slate-900">8 <span className="text-sm font-medium text-slate-400">개</span></h3>
          </div>
        </div>

        <div className="bg-white p-6 rounded-[24px] border border-slate-200 shadow-sm flex items-center gap-5">
          <div className="w-12 h-12 bg-slate-50 rounded-2xl flex items-center justify-center text-slate-600">
            <BarChart3 size={24} />
          </div>
          <div>
            <p className="text-slate-400 text-[10px] font-black uppercase tracking-widest">Avg. Data Quality</p>
            <h3 className="text-2xl font-black text-slate-900">92 <span className="text-sm font-medium text-slate-400">%</span></h3>
          </div>
        </div>
      </div>

      {/* Main Content Split Area */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        
        {/* Tree Explorer (2/3) */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white rounded-[32px] border border-slate-200 shadow-sm overflow-hidden">
            <div className="p-6 border-b border-slate-100 flex items-center justify-between">
              <h2 className="text-lg font-black text-slate-900">공급망 계층 탐색기</h2>
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                <span className="text-[10px] font-black text-slate-500 uppercase tracking-widest">Real-time Sync Active</span>
              </div>
            </div>
            
            <div className="p-6">
              {/* Hierarchical Node Tree */}
              <div className="space-y-4">
                {supplyChainNodes.map(root => (
                  <div key={root.id} className="space-y-4">
                    {/* Root Node */}
                    <div className="flex items-center gap-4 p-5 bg-slate-900 rounded-3xl text-white shadow-xl shadow-slate-200">
                      <div className="w-10 h-10 bg-blue-600 rounded-xl flex items-center justify-center">
                        <Zap size={20} fill="white" />
                      </div>
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <h4 className="font-black text-sm">{root.name}</h4>
                          <span className="text-[9px] font-black bg-white/20 px-1.5 py-0.5 rounded uppercase tracking-widest">{root.type}</span>
                        </div>
                        <p className="text-[10px] text-slate-400 font-medium">{root.location}</p>
                      </div>
                      <div className="text-right">
                        <p className="text-[10px] text-slate-500 font-black uppercase tracking-tighter">Total PCF</p>
                        <p className="text-sm font-black">{root.emissions.toLocaleString()} t</p>
                      </div>
                      <ChevronDown size={20} className="text-slate-500" />
                    </div>

                    {/* Children Nodes */}
                    <div className="pl-8 border-l-2 border-slate-100 ml-5 space-y-4 pt-2">
                      {root.children.map(child => (
                        <div key={child.id} className="group relative flex items-center gap-4 p-4 bg-white border border-slate-200 rounded-2xl hover:border-emerald-200 hover:shadow-lg hover:shadow-emerald-50 transition-all">
                          <div className={cn(
                            "w-8 h-8 rounded-lg flex items-center justify-center transition-colors",
                            child.risk === 'High' ? "bg-rose-50 text-rose-500" : "bg-slate-50 text-slate-400 group-hover:bg-emerald-50 group-hover:text-emerald-500"
                          )}>
                            <Building2 size={16} />
                          </div>
                          <div className="flex-1">
                            <h5 className="font-bold text-[13px] text-slate-900">{child.name}</h5>
                            <p className="text-[10px] text-slate-400 font-medium">{child.category} · {child.location}</p>
                          </div>
                          <div className="text-right flex items-center gap-6">
                            <div>
                              <p className="text-[9px] text-slate-400 font-black uppercase tracking-tighter">Emissions</p>
                              <p className="text-xs font-black text-slate-700">{child.emissions.toLocaleString()} t</p>
                            </div>
                            <div className="w-16">
                              <span className={cn(
                                "inline-flex items-center px-2 py-0.5 rounded-md text-[9px] font-black uppercase tracking-widest border",
                                child.risk === 'High' ? "bg-rose-50 text-rose-600 border-rose-100" : "bg-emerald-50 text-emerald-600 border-emerald-100"
                              )}>
                                {child.risk} Risk
                              </span>
                            </div>
                          </div>
                          <button className="opacity-0 group-hover:opacity-100 p-1.5 bg-slate-900 text-white rounded-lg transition-opacity">
                            <ArrowRight size={14} />
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
          
          <div className="bg-blue-600 rounded-[28px] p-8 text-white relative overflow-hidden shadow-2xl shadow-blue-200">
            <div className="relative z-10 space-y-4">
              <div className="flex items-center gap-2">
                <Info size={18} />
                <h4 className="font-black text-sm uppercase tracking-widest">Supply Chain Insight</h4>
              </div>
              <p className="text-blue-100 text-sm leading-relaxed max-w-lg">
                현재 '알파메탈 주식회사'의 탄소 데이터 신뢰도가 Proxy 계수 사용으로 인해 Risk가 높게 측정되었습니다. 
                해당 협력사에 보완 요청(RFI)을 보내어 정밀 실측 데이터를 확보할 것을 권장합니다.
              </p>
              <button className="bg-white text-blue-600 px-6 py-2.5 rounded-xl font-black text-[11px] uppercase tracking-widest hover:bg-blue-50 transition-colors shadow-lg">
                RFI 발송하기
              </button>
            </div>
            <Globe size={180} className="absolute -right-10 -bottom-10 text-blue-500/30 rotate-12" />
          </div>
        </div>

        {/* Risk Distribution (1/3) */}
        <div className="space-y-6">
          <div className="bg-white rounded-[32px] border border-slate-200 shadow-sm p-8 space-y-6">
            <h3 className="text-lg font-black text-slate-900 tracking-tight">공급망 리스크 분포</h3>
            
            <div className="space-y-6">
              {[
                { label: 'Raw Material (Mining)', value: 45, color: 'bg-rose-500' },
                { label: 'Cell Manufacturing', value: 32, color: 'bg-blue-500' },
                { label: 'Logistics', value: 15, color: 'bg-emerald-500' },
                { label: 'Assembly', value: 8, color: 'bg-amber-500' },
              ].map((item, idx) => (
                <div key={idx} className="space-y-2">
                  <div className="flex justify-between text-[11px] font-black uppercase tracking-tight">
                    <span className="text-slate-500">{item.label}</span>
                    <span className="text-slate-900">{item.value}%</span>
                  </div>
                  <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                    <div className={cn("h-full rounded-full transition-all duration-1000", item.color)} style={{ width: `${item.value}%` }} />
                  </div>
                </div>
              ))}
            </div>

            <div className="pt-4 border-t border-slate-100">
              <p className="text-[11px] text-slate-400 font-medium leading-relaxed italic">
                * 위 차트는 전체 Scope 3 배출량 중 각 공정 단계별 기여도를 나타냅니다. 
                현재 채굴 단계의 배출량이 가장 높으며, 고탄소 원재료 대체 전략이 필요합니다.
              </p>
            </div>
          </div>
          
          <div className="bg-slate-950 rounded-[32px] p-8 text-white space-y-6">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-blue-600 rounded-xl flex items-center justify-center">
                <BarChart3 size={20} />
              </div>
              <h4 className="font-black text-sm uppercase tracking-widest">Regional Heatmap</h4>
            </div>
            <div className="aspect-square bg-slate-900 rounded-2xl flex items-center justify-center border border-slate-800 relative overflow-hidden">
              <div className="text-[10px] text-slate-500 font-bold uppercase tracking-[0.2em] text-center z-10">
                Map Visualization<br/>Coming Soon
              </div>
              {/* Fake grid lines for a map feel */}
              <div className="absolute inset-0 opacity-10 grid grid-cols-6 grid-rows-6">
                {Array.from({ length: 36 }).map((_, i) => (
                  <div key={i} className="border border-white/50" />
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
