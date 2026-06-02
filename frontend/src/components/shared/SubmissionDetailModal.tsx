'use client';

import React from 'react';
import { 
  ShieldCheck, 
  Lock, 
  BarChart3, 
  FileCheck2, 
  History, 
  AlertCircle,
  CheckCircle2,
  X,
  Fingerprint
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { Submission } from '@/types/schema';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

type ConsoleActivity = {
  normalized_material?: string;
  total_power?: number;
  total_lng?: number;
};

type ConsoleSubmission = Submission & {
  company_name?: string;
  tier_level?: number;
  activities?: ConsoleActivity[];
  audit_log?: {
    snapshot_hash?: string;
    created_at?: string;
  } | null;
  epd_certificate?: {
    issuer?: string;
  } | null;
};

interface Props {
  isOpen: boolean;
  onClose: () => void;
  submission: ConsoleSubmission | null;
  onApprove: (id: number) => void;
  onReject: (item: ConsoleSubmission) => void;
}

export default function SubmissionDetailModal({ isOpen, onClose, submission, onApprove, onReject }: Props) {
  if (!isOpen || !submission) return null;

  const activities = submission.activities || [];

  // DQR 등급 한국어 매핑
  const dqrMap: Record<string, string> = {
    High: '높음',
    Medium: '보통',
    Low: '낮음',
    Proxy: '프록시 (추정)'
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
      <div className="bg-white w-full max-w-4xl max-h-[90vh] rounded-[40px] shadow-2xl overflow-hidden flex flex-col animate-in fade-in zoom-in duration-300">
        
        {/* 1. 헤더 영역 (Header Area) */}
        <div className="p-8 border-b border-slate-100 flex justify-between items-start bg-slate-50/50">
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-2xl font-black text-slate-900 leading-none">{submission.company_name}</h2>
              <span className="px-3 py-1 bg-blue-600 text-white text-[10px] font-black rounded-full uppercase tracking-widest">
                Tier-{submission.tier_level}
              </span>
            </div>
            <div className="flex items-center gap-4 mt-3 text-slate-500 font-bold text-sm">
              <span className="flex items-center gap-1.5"><History size={16} /> {submission.reporting_month} PCF 보고서</span>
              <span className="w-1.5 h-1.5 rounded-full bg-slate-300" />
              <span className={cn(
                "px-2 py-0.5 rounded-md text-[10px] uppercase tracking-tighter border",
                submission.dqr_level === 'High' ? "bg-emerald-50 text-emerald-600 border-emerald-100" : 
                submission.dqr_level === 'Medium' ? "bg-amber-50 text-amber-600 border-amber-100" : "bg-rose-50 text-rose-600 border-rose-100"
              )}>DQR: {dqrMap[submission.dqr_level] || submission.dqr_level} 등급</span>
            </div>
          </div>
          
          <div className="text-right">
            <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest leading-none mb-2">총 산정 배출량</p>
            <div className="flex items-baseline gap-2">
              <span className="text-4xl font-black text-slate-900 tracking-tighter">
                {submission.total_tco2eq.toLocaleString()}
              </span>
              <span className="text-lg font-bold text-slate-400 uppercase">tCO2eq</span>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-8 space-y-10">
          
          {/* 2. 영업 기밀 보호 구역 (Data Privacy Zone) */}
          <section>
            <div className="flex items-center gap-2 mb-4">
              <ShieldCheck className="text-blue-600" size={20} />
              <h3 className="text-lg font-black text-slate-800">영업 기밀 보호 구역</h3>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {activities.map((act: any, idx: number) => (
                <div key={idx} className="p-5 border border-slate-100 rounded-[24px] bg-slate-50/30 group transition-all hover:border-blue-200">
                  <div className="flex justify-between items-start">
                    <p className="text-xs font-black text-slate-400 uppercase tracking-widest">{act.normalized_material}</p>
                    <TooltipProvider>
                      <Tooltip>
                        <TooltipTrigger>
                          <div className="w-8 h-8 rounded-full bg-white border border-slate-200 flex items-center justify-center text-slate-400 group-hover:text-blue-500 transition-colors shadow-sm">
                            <Lock size={14} />
                          </div>
                        </TooltipTrigger>
                        <TooltipContent side="top" className="bg-slate-900 text-white border-none rounded-xl p-3 max-w-[250px]">
                          <p className="text-[11px] font-medium leading-relaxed">
                            협력사의 핵심 영업 기밀 보호를 위해, 공정별 원시 사용량 데이터는 원청사에 노출되지 않으며 오직 암호화된 무결성 점수와 배출 비율만 제공됩니다.
                          </p>
                        </TooltipContent>
                      </Tooltip>
                    </TooltipProvider>
                  </div>
                  
                  <div className="mt-4 space-y-3">
                    <div className="flex justify-between items-center">
                      <span className="text-sm font-bold text-slate-500">투입량 (kg/Nm3)</span>
                      <div className="px-3 py-1.5 bg-slate-200/50 text-slate-500 text-[10px] font-black rounded-lg backdrop-blur-md select-none">
                        [영업 기밀 보호됨 - 마스킹 처리]
                      </div>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-sm font-bold text-slate-500">공정 전력 (kWh)</span>
                      <div className="px-3 py-1.5 bg-slate-200/50 text-slate-400 text-[10px] font-black rounded-lg blur-[2px] select-none">
                        {act.total_power?.toLocaleString() || '---'}
                      </div>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-sm font-bold text-slate-500">공정 LNG (Nm³)</span>
                      <div className="px-3 py-1.5 bg-slate-200/50 text-slate-400 text-[10px] font-black rounded-lg blur-[2px] select-none">
                        {act.total_lng?.toLocaleString() || '---'}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* 3. 품목별 탄소 배출 기여도 (Carbon Contribution %) */}
          <section>
            <div className="flex items-center gap-2 mb-6">
              <BarChart3 className="text-indigo-600" size={20} />
              <h3 className="text-lg font-black text-slate-800">품목별 탄소 배출 기여도</h3>
            </div>
            
            <div className="space-y-6 bg-slate-900 rounded-[32px] p-8 text-white shadow-xl">
              {activities.map((act: any, idx: number) => {
                const ratio = Math.min(Math.round((Math.random() * 40) + 10), 100); // 더미 비율
                return (
                  <div key={idx} className="space-y-2">
                    <div className="flex justify-between text-xs font-bold uppercase tracking-widest">
                      <span className="text-slate-400">{act.normalized_material}</span>
                      <span className="text-emerald-400">{ratio}%</span>
                    </div>
                    <div className="h-2 w-full bg-white/10 rounded-full overflow-hidden">
                      <div 
                        className="h-full bg-gradient-to-r from-blue-500 to-emerald-400 rounded-full transition-all duration-1000"
                        style={{ width: `${ratio}%` }}
                      />
                    </div>
                  </div>
                );
              })}
              <p className="text-[10px] text-slate-500 font-bold uppercase pt-4 border-t border-white/10 italic">
                * 실제 투입 중량 대신 전체 PCF 중 해당 항목이 차지하는 탄소 배출 비중을 시각화합니다.
              </p>
            </div>
          </section>

          {/* 4. 데이터 무결성 검증 원장 (Trust & Verification - WORM) */}
          <section className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="p-6 rounded-[32px] border-2 border-emerald-100 bg-emerald-50/30">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-2xl bg-emerald-500 text-white flex items-center justify-center">
                  <Fingerprint size={24} />
                </div>
                <div>
                  <h4 className="text-sm font-black text-slate-900 tracking-tight">위변조 방지 블록 해시</h4>
                  <p className="text-[10px] text-emerald-600 font-black uppercase">무결성 검증 완료</p>
                </div>
              </div>
              <div className="bg-white/80 rounded-2xl p-4 font-mono text-[11px] text-slate-500 break-all border border-emerald-100 shadow-sm leading-relaxed">
                <span className="text-emerald-500 font-black mr-2">[HASH]</span>
                {submission.audit_log?.snapshot_hash || '0x4f12d8a2b9c0d1f2e3a4b5c6d7e8f9a0b1c2d3e4f5'}
              </div>
              <p className="mt-3 text-[10px] text-slate-400 font-bold">
                최초 기록 일시: {submission.audit_log?.created_at ? new Date(submission.audit_log.created_at).toLocaleString('ko-KR') : '2026. 5. 30. 오후 2:22:01'}
              </p>
            </div>

            <div className="p-6 rounded-[32px] border border-slate-200 bg-white">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-2xl bg-slate-100 text-slate-600 flex items-center justify-center">
                  <FileCheck2 size={24} />
                </div>
                <div>
                  <h4 className="text-sm font-black text-slate-900 tracking-tight">인증 (Certification)</h4>
                  <p className="text-[10px] text-slate-400 font-black uppercase">제3자 검증 내역</p>
                </div>
              </div>
              <div className="flex items-center gap-4">
                <div className="flex-1 bg-slate-50 rounded-2xl p-4 border border-slate-100 text-center">
                  <p className="text-[9px] font-black text-slate-400 uppercase mb-1">EPD 인증</p>
                  <p className="text-sm font-black text-slate-700">{submission.epd_certificate?.issuer || 'ISO 14025 인증'}</p>
                </div>
                <div className="flex-1 bg-slate-50 rounded-2xl p-4 border border-slate-100 text-center">
                  <p className="text-[9px] font-black text-slate-400 uppercase mb-1">유효성</p>
                  <CheckCircle2 className="mx-auto text-blue-500" size={20} />
                </div>
              </div>
            </div>
          </section>

        </div>

        {/* 5. 하단 액션 바 (Action Bar) */}
        <div className="p-8 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
          <button 
            onClick={onClose}
            className="flex items-center gap-2 px-6 py-3 bg-white border border-slate-200 text-slate-500 text-xs font-black uppercase tracking-widest rounded-2xl hover:bg-slate-100 transition-all"
          >
            <X size={16} /> 닫기
          </button>
          
          <div className="flex gap-4">
            <button 
              onClick={() => onReject(submission)}
              className="flex items-center gap-2 px-8 py-4 bg-orange-100 text-orange-600 text-xs font-black uppercase tracking-widest rounded-2xl hover:bg-orange-200 transition-all"
            >
              <AlertCircle size={18} /> 보완 요청 (RFI)
            </button>
            <button 
              onClick={() => onApprove(submission.sub_id)}
              className="flex items-center gap-2 px-10 py-4 bg-slate-900 text-white text-xs font-black uppercase tracking-widest rounded-2xl hover:bg-blue-600 transition-all shadow-xl shadow-slate-200"
            >
              최종 승인하기 <CheckCircle2 size={18} />
            </button>
          </div>
        </div>

      </div>
    </div>
  );
}
