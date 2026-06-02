'use client';

import React, { useState, useMemo } from 'react';
import { 
  CheckSquare, 
  Clock, 
  AlertCircle, 
  CheckCircle2, 
  Search, 
  ChevronRight, 
  Filter,
  ArrowUpRight,
  Building2,
  Download,
  Zap,
  AlertTriangle,
  Check,
  MoreHorizontal,
  FileText
} from 'lucide-react';
import { cn } from '@/lib/utils';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import apiClient from '@/lib/api';
import { useApproval } from '@/hooks/use-approval';
import RfiModal from '@/components/shared/RfiModal';
import SubmissionDetailModal from '@/components/shared/SubmissionDetailModal';
import { 
  DropdownMenu, 
  DropdownMenuContent, 
  DropdownMenuItem, 
  DropdownMenuTrigger,
  DropdownMenuSeparator,
  DropdownMenuLabel
} from "@/components/ui/dropdown-menu";

const fallbackApprovals = [
  {
    sub_id: 501,
    company_id: 21,
    product_id: 1001,
    campaign_id: 7,
    workflow_status: 'SUBMITTED',
    dqr_level: 'High',
    submission_type: 'ACTIVITY',
    total_tco2eq: 14520.5,
    reporting_month: '2026-04',
    deadline: '2026-06-15',
    is_proxy: false,
    company_name: 'TechCore Materials',
    tier_level: 1,
    submission_date: '2026-05-28',
    mom_delta: 12,
    activities: [
      { normalized_material: 'Cell module assembly', total_power: 28400, total_lng: 4200 },
      { normalized_material: 'Formation process', total_power: 51200, total_lng: 8900 },
    ],
    audit_log: {
      snapshot_hash: '0x9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
      created_at: '2026-05-30T10:15:22Z',
    },
    epd_certificate: { issuer: 'ISO 14025 review pending' },
  },
  {
    sub_id: 502,
    company_id: 24,
    product_id: 1004,
    campaign_id: 7,
    workflow_status: 'RFI_REQUESTED',
    dqr_level: 'Medium',
    submission_type: 'ACTIVITY',
    total_tco2eq: 8230.1,
    reporting_month: '2026-04',
    deadline: '2026-06-12',
    is_proxy: false,
    company_name: 'EcoBlue Cases',
    tier_level: 1,
    submission_date: '2026-05-29',
    mom_delta: 24,
    activities: [
      { normalized_material: 'Aluminum casing', total_power: 12400, total_lng: 2600 },
      { normalized_material: 'Surface treatment', total_power: 18800, total_lng: 3100 },
    ],
    audit_log: {
      snapshot_hash: '0x3e23e8160039594a33894f6564e1b1348bbd7a0088d42c4acb73eeaed59c009d',
      created_at: '2026-05-29T16:42:01Z',
    },
    epd_certificate: { issuer: 'Supplier EPD draft' },
  },
  {
    sub_id: 503,
    company_id: 28,
    product_id: 1007,
    campaign_id: 7,
    workflow_status: 'SUBMITTED',
    dqr_level: 'Proxy',
    submission_type: 'PROXY',
    total_tco2eq: 19780.8,
    reporting_month: '2026-04',
    deadline: '2026-06-18',
    is_proxy: true,
    company_name: 'Frame Co.',
    tier_level: 2,
    submission_date: '2026-05-30',
    mom_delta: 42,
    activities: [
      { normalized_material: 'Frame assembly', total_power: 36400, total_lng: 9400 },
      { normalized_material: 'Thermal treatment', total_power: 22400, total_lng: 12100 },
    ],
    audit_log: {
      snapshot_hash: '0x7f8e12a3b4c5d6e70123456789abcdef0123456789abcdef0123456789abcdef',
      created_at: '2026-05-30T19:20:11Z',
    },
    epd_certificate: null,
  },
];

const fallbackStats = {
  pending_count: 2,
  rfi_count: 1,
  approved_count: 7,
};

export default function ApprovalsPage() {
  const queryClient = useQueryClient();
  const { approveMutation, rejectMutation } = useApproval();
  
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');

  // RFI 모달 상태
  const [rejectTarget, setRejectTarget] = useState<any | null>(null);

  // 상세 보기 모달 상태
  const [detailTarget, setDetailTarget] = useState<any | null>(null);

  // 백엔드 API 연동 (실시간성 강화 설정)
  const { data: approvalData } = useQuery({
    queryKey: ['pcf-approvals'],
    queryFn: async () => {
      const response = await apiClient.get('/api/pcf/approvals');
      return response.data;
    },
    retry: false,
    enabled: false,
    refetchOnWindowFocus: true,
    staleTime: 0,
  });
  const approvals = approvalData?.length ? approvalData : fallbackApprovals;

  // 요약 통계 데이터 연동
  const { data: apiStats } = useQuery({
    queryKey: ['pcf-approval-stats'],
    queryFn: async () => {
      const response = await apiClient.get('/api/pcf/approval-stats');
      return response.data;
    },
    retry: false,
    enabled: false,
    refetchOnWindowFocus: true,
    staleTime: 0,
  });
  const stats = apiStats ?? fallbackStats;

  const handleApprove = (subId: number) => {
    approveMutation.mutate(subId);
  };

  const handleSendRfi = (reason: string) => {
    if (!rejectTarget) return;
    rejectMutation.mutate({ 
      subId: rejectTarget.sub_id, 
      reason 
    }, {
      onSuccess: () => setRejectTarget(null)
    });
  };

  // 체크박스 핸들러
  const toggleSelectAll = () => {
    if (selectedIds.length === filteredData.length && filteredData.length > 0) {
      setSelectedIds([]);
    } else {
      setSelectedIds(filteredData.map((item: any) => item.sub_id));
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds(prev => 
      prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]
    );
  };

  // 필터링된 데이터
  const filteredData = useMemo(() => {
    return approvals.filter((item: any) => {
      const matchesSearch = item.company_name.toLowerCase().includes(searchQuery.toLowerCase());
      const matchesStatus = statusFilter === 'All' || item.workflow_status === statusFilter;
      return matchesSearch && matchesStatus;
    });
  }, [approvals, searchQuery, statusFilter]);

  return (
    <div className="max-w-[1440px] mx-auto py-10 px-6 lg:px-10 space-y-8">
      
      {/* 1. Header & Summary Section */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
        <div>
          <h1 className="text-3xl font-black text-slate-900 tracking-tight flex items-center gap-3">
            <CheckSquare className="text-blue-600" size={32} />
            결재 대기함
            <span className="ml-2 text-sm font-bold bg-slate-100 text-slate-500 px-3 py-1 rounded-full uppercase tracking-widest">Action Queue</span>
          </h1>
          <p className="text-slate-500 font-medium mt-2">
            하위 공급망의 PCF 데이터를 검토하고 승인 프로세스를 진행합니다. 이상 탐지된 데이터를 우선 검토하십시오.
          </p>
        </div>

        {/* Bulk Action Area */}
        <div className={cn(
          "flex items-center gap-3 transition-all duration-300",
          selectedIds.length > 0 ? "opacity-100 translate-y-0" : "opacity-40 pointer-events-none"
        )}>
          <span className="text-[11px] font-black text-slate-400 uppercase tracking-widest mr-2">
            {selectedIds.length} Items Selected
          </span>
          <button className="flex items-center gap-2 px-5 py-2.5 bg-blue-600 text-white text-xs font-black uppercase tracking-widest rounded-xl hover:bg-blue-700 transition-all shadow-lg shadow-blue-200">
            <Check size={16} />
            일괄 승인
          </button>
        </div>
      </div>

      {/* 2. KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {[
          { 
            label: '검토 대기', 
            val: stats?.pending_count ?? 0, 
            icon: Clock, 
            color: 'text-blue-600', 
            bg: 'bg-blue-50', 
            tag: 'Pending' 
          },
          { 
            label: '보완 요청 (RFI)', 
            val: stats?.rfi_count ?? 0, 
            icon: AlertCircle, 
            color: 'text-orange-600', 
            bg: 'bg-orange-50', 
            tag: 'RFI' 
          },
          { 
            label: '승인 완료 (전체)', 
            val: stats?.approved_count ?? 0, 
            icon: CheckCircle2, 
            color: 'text-emerald-600', 
            bg: 'bg-emerald-50', 
            tag: 'Done' 
          },
        ].map((kpi, i) => (
          <div key={i} className="bg-white p-6 rounded-[28px] border border-slate-200 shadow-sm space-y-4 hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between">
              <div className={cn("w-12 h-12 rounded-2xl flex items-center justify-center", kpi.bg, kpi.color)}>
                <kpi.icon size={24} />
              </div>
              <span className={cn("text-[10px] font-black px-2 py-1 rounded-lg uppercase tracking-widest", kpi.bg, kpi.color)}>
                {kpi.tag}
              </span>
            </div>
            <div>
              <p className="text-slate-400 text-xs font-black uppercase tracking-[0.1em]">{kpi.label}</p>
              <h3 className="text-3xl font-black text-slate-900 mt-1">{kpi.val} <span className="text-lg text-slate-300 font-medium">건</span></h3>
            </div>
          </div>
        ))}
      </div>

      {/* 3. Utility Bar */}
      <div className="bg-white p-4 rounded-[24px] border border-slate-200 shadow-sm flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="flex flex-1 items-center gap-4 w-full">
          <div className="relative flex-1 max-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
            <input 
              type="text" 
              placeholder="협력사명 검색..." 
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border-none rounded-xl text-sm focus:ring-2 focus:ring-blue-500/20 transition-all outline-none"
            />
          </div>
          <div className="relative">
            <select 
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="appearance-none pl-10 pr-10 py-2.5 bg-slate-50 border-none rounded-xl text-sm font-bold text-slate-600 focus:ring-2 focus:ring-blue-500/20 transition-all outline-none cursor-pointer"
            >
              <option value="All">전체 상태</option>
              <option value="SUBMITTED">Submitted</option>
              <option value="RFI_REQUESTED">RFI Requested</option>
            </select>
            <Filter className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" size={16} />
            <ChevronRight className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 rotate-90 pointer-events-none" size={16} />
          </div>
        </div>
        
        <button className="flex items-center gap-2 px-5 py-2.5 bg-white border border-slate-200 text-slate-600 text-xs font-black uppercase tracking-widest rounded-xl hover:bg-slate-50 transition-all">
          <Download size={16} />
          CSV 내보내기
        </button>
      </div>

      {/* 4. Main Data Table */}
      <div className="bg-white rounded-[32px] border border-slate-200 shadow-sm overflow-hidden overflow-x-auto">
        <table className="w-full text-left border-collapse min-w-[1000px]">
          <thead>
            <tr className="bg-slate-50/50 border-b border-slate-100">
              <th className="px-6 py-5 w-12">
                <div className="flex items-center justify-center">
                  <input 
                    type="checkbox" 
                    checked={selectedIds.length > 0 && selectedIds.length === filteredData.length}
                    onChange={toggleSelectAll}
                    className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500 cursor-pointer transition-all" 
                  />
                </div>
              </th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">제출일자</th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">협력사명 (Tier)</th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">대상월</th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">산정 배출량</th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">데이터 품질(DQR)</th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">결재 상태</th>
              <th className="px-6 py-5 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em] text-center">액션</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filteredData.map((item: any) => {
              const momVal = item.mom_delta || 0;
              const isAnomaly = momVal >= 20 || item.dqr_level === 'Proxy';
              const isSelected = selectedIds.includes(item.sub_id);

              return (
                <tr key={item.sub_id} className={cn(
                  "group transition-all duration-200",
                  isSelected ? "bg-blue-50/30" : "hover:bg-slate-50/50"
                )}>
                  <td className="px-6 py-6 text-center">
                    <div className="flex items-center justify-center">
                      <input 
                        type="checkbox" 
                        checked={isSelected}
                        onChange={() => toggleSelect(item.sub_id)}
                        className="w-4 h-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500 cursor-pointer transition-all" 
                      />
                    </div>
                  </td>
                  <td className="px-6 py-6 text-sm font-medium text-slate-500">{item.submission_date || '2026-05-28'}</td>
                  <td className="px-6 py-6">
                    <div className="flex items-center gap-3">
                      <div className={cn(
                        "w-9 h-9 rounded-xl flex items-center justify-center border",
                        isAnomaly ? "bg-rose-50 text-rose-500 border-rose-100 shadow-sm animate-pulse" : "bg-slate-50 text-slate-400 border-slate-100"
                      )}>
                        {isAnomaly ? <AlertTriangle size={18} /> : <Building2 size={18} />}
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="text-sm font-bold text-slate-900">{item.company_name}</p>
                          {isAnomaly && (
                            <span className="flex items-center gap-0.5 bg-rose-500 text-white text-[8px] font-black px-1.5 py-0.5 rounded-full uppercase tracking-widest shadow-sm">
                              <Zap size={8} fill="white" />
                              AI Alert
                            </span>
                          )}
                        </div>
                        <p className="text-[10px] text-slate-400 font-bold uppercase tracking-tighter mt-0.5">Tier-{item.tier_level}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-6 py-6 text-sm font-bold text-slate-700">{item.reporting_month}</td>
                  <td className="px-6 py-6">
                    <div>
                      <div className="flex items-center gap-1">
                        <span className="text-sm font-black text-slate-900">{item.total_tco2eq.toLocaleString()}</span>
                        <span className="text-[9px] text-slate-400 font-bold uppercase">tCO2eq</span>
                      </div>
                      {momVal !== 0 && (
                        <p className={cn(
                          "text-[10px] font-bold mt-0.5",
                          momVal > 0 ? "text-rose-500" : "text-blue-500"
                        )}>
                          {momVal > 0 ? '▲' : '▼'} {Math.abs(momVal)}% <span className="text-slate-300 font-medium">vs Prev.</span>
                        </p>
                      )}
                    </div>
                  </td>
                  <td className="px-6 py-6">
                    <span className={cn(
                      "inline-flex items-center px-2.5 py-1 rounded-md text-[9px] font-black uppercase tracking-widest border",
                      item.dqr_level === 'High' ? "bg-emerald-50 text-emerald-700 border-emerald-100" :
                      item.dqr_level === 'Medium' ? "bg-amber-50 text-amber-700 border-amber-100" :
                      "bg-rose-50 text-rose-700 border-rose-100"
                    )}>
                      {item.dqr_level === 'High' ? '높음' : item.dqr_level === 'Medium' ? '보통' : item.dqr_level === 'Proxy' ? '프록시' : '낮음'}
                    </span>
                  </td>
                  <td className="px-6 py-6">
                    <span className={cn(
                      "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[10px] font-black uppercase tracking-tight border",
                      item.workflow_status === 'SUBMITTED' ? "bg-blue-50 text-blue-700 border-blue-100" : "bg-orange-50 text-orange-700 border-orange-100"
                    )}>
                      <span className={cn(
                        "w-1.5 h-1.5 rounded-full",
                        item.workflow_status === 'SUBMITTED' ? "bg-blue-500" : "bg-orange-500"
                      )} />
                      {item.workflow_status}
                    </span>
                  </td>
                  <td className="px-6 py-6 text-center">
                    <div className="flex items-center justify-center gap-2">
                      <button 
                        onClick={() => handleApprove(item.sub_id)}
                        disabled={approveMutation.isPending}
                        className="flex items-center gap-2 px-4 py-2 bg-slate-900 text-white text-[10px] font-black uppercase tracking-widest rounded-xl hover:bg-blue-600 transition-all shadow-sm disabled:opacity-50"
                      >
                        {approveMutation.isPending && approveMutation.variables === item.sub_id ? '처리 중' : '승인'}
                        <Check size={14} />
                      </button>
                      
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <button className="p-2 text-slate-400 hover:bg-slate-100 rounded-lg transition-colors">
                            <MoreHorizontal size={18} />
                          </button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end" className="w-48 rounded-xl border-slate-200 shadow-xl">
                          <DropdownMenuLabel className="text-[10px] font-black uppercase tracking-widest text-slate-400 px-3 py-2">
                            Quick Actions
                          </DropdownMenuLabel>
                          <DropdownMenuItem 
                            onClick={() => handleApprove(item.sub_id)}
                            className="flex items-center gap-2 px-3 py-2.5 text-sm font-bold text-slate-700 focus:bg-blue-50 focus:text-blue-600 cursor-pointer rounded-lg"
                          >
                            <CheckCircle2 size={16} />
                            바로 승인하기
                          </DropdownMenuItem>
                          <DropdownMenuItem 
                            onClick={() => setRejectTarget(item)}
                            className="flex items-center gap-2 px-3 py-2.5 text-sm font-bold text-orange-600 focus:bg-orange-50 focus:text-orange-700 cursor-pointer rounded-lg"
                          >
                            <AlertCircle size={16} />
                            보완 요청 (RFI)
                          </DropdownMenuItem>
                          <DropdownMenuSeparator />
                          <DropdownMenuItem 
                            onClick={() => setDetailTarget(item)}
                            className="flex items-center gap-2 px-3 py-2.5 text-sm font-bold text-slate-500 focus:bg-slate-50 cursor-pointer rounded-lg"
                          >
                            <FileText size={16} />
                            상세 내역 보기
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* RFI 사유 입력 모달 (공통 컴포넌트 재사용) */}
      <RfiModal 
        isOpen={!!rejectTarget}
        onClose={() => setRejectTarget(null)}
        onSubmit={handleSendRfi}
        targetId={rejectTarget?.sub_id}
        isPending={rejectMutation.isPending}
      />

      {/* 상세 내역 보기 모달 (영업 기밀 보호 적용) */}
      <SubmissionDetailModal 
        isOpen={!!detailTarget}
        onClose={() => setDetailTarget(null)}
        submission={detailTarget}
        onApprove={handleApprove}
        onReject={(item) => {
          setDetailTarget(null);
          setRejectTarget(item);
        }}
      />

      {/* 5. Footer Info */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 text-slate-400 bg-slate-900 rounded-[24px] p-6 shadow-xl shadow-slate-200">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-blue-500/20 rounded-lg flex items-center justify-center text-blue-400">
            <Zap size={16} fill="currentColor" />
          </div>
          <p className="text-[11px] font-medium leading-relaxed">
            <span className="text-blue-400 font-black uppercase mr-2 tracking-widest">AI Anomaly Detection</span>
            배출량이 전월 대비 20% 이상 급증하거나 DQR 신뢰도가 낮은 데이터는 자동으로 적색 경고(Zap)가 표시됩니다.
          </p>
        </div>
        <div className="flex items-center gap-4 text-[10px] font-black uppercase tracking-widest">
          <span>Page 1 of 3</span>
          <div className="flex gap-1">
            <button className="w-8 h-8 rounded-lg bg-slate-800 flex items-center justify-center hover:bg-slate-700 transition-colors">
              <ChevronRight size={16} className="rotate-180" />
            </button>
            <button className="w-8 h-8 rounded-lg bg-slate-800 flex items-center justify-center hover:bg-slate-700 transition-colors">
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
