'use client';

import React, { useState } from 'react';
import { 
  Settings as SettingsIcon, 
  Building2, 
  ShieldCheck, 
  Key, 
  Users, 
  Save, 
  Copy, 
  Lock, 
  Mail, 
  Phone, 
  ExternalLink,
  CheckCircle2,
  AlertTriangle,
  RefreshCcw,
  UserCheck
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useToast } from '@/hooks/use-toast';

/**
 * L-Energy PCF 거버넌스 플랫폼 설정 페이지
 * 기업 정보, 시스템 보안, 협력사 계정 관리를 포함한 B2B SaaS 최적화 설정 화면
 */
export default function SettingsPage() {
  const { toast } = useToast();
  const [isSaving, setIsSaving] = useState(false);
  
  // 현재 로그인된 유저 정보 (예시 데이터: 원청 관리자 기준)
  // 실제 연동 시 AuthContext 또는 API를 통해 가져옵니다.
  const [userContext] = useState({
    companyName: 'LG Energy Solution',
    registrationNo: '107-81-12345',
    repName: '권영수',
    contact: '02-3773-1114',
    tierLevel: 0, // 0: 원청사, 1+: 협력사
    email: 'admin@lges.com'
  });

  // 시스템 보안 설정 상태
  const [mfaEnabled, setMfaEnabled] = useState(true);
  const [apiKey] = useState('le_live_8f3a9d2c1b7e5f4g6h0j9k8l7m6n5b4v3c2x1');

  // 협력사 계정 데이터 (원청 관리자 전용 예시)
  const [suppliers] = useState([
    { id: 1, name: 'C-PACK', tier: 1, status: 'Active', manager: '김철수' },
    { id: 2, name: 'Alpha Metal', tier: 2, status: 'Active', manager: '이영희' },
    { id: 3, name: 'Carbon Tech', tier: 2, status: 'Inactive', manager: '박지민' },
    { id: 4, name: 'Eco Materials', tier: 1, status: 'Active', manager: '최수호' },
  ]);

  // 변경 사항 저장 핸들러
  const handleSave = async () => {
    setIsSaving(true);
    // 실제 API 연동 시점: await apiClient.post('/api/settings/update', data);
    await new Promise(resolve => setTimeout(resolve, 1200)); // 시뮬레이션
    setIsSaving(false);
    
    toast({
      title: '설정 저장 완료',
      description: '기업 및 시스템 보안 설정이 안전하게 업데이트되었습니다.',
    });
  };

  // API 키 복사 핸들러
  const copyApiKey = () => {
    navigator.clipboard.writeText(apiKey);
    toast({
      title: '복사 완료',
      description: 'API 인증 키가 클립보드에 저장되었습니다.',
    });
  };

  const isBuyer = userContext.tierLevel === 0;

  return (
    <div className="max-w-[1200px] mx-auto py-10 px-6 lg:px-10 space-y-10 animate-in fade-in duration-500">
      
      {/* 페이지 타이틀 */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 border-b border-slate-100 pb-8">
        <div>
          <h1 className="text-3xl font-black text-slate-900 tracking-tight flex items-center gap-3">
            <SettingsIcon className="text-blue-600" size={32} />
            시스템 및 기업 설정
          </h1>
          <p className="text-slate-500 font-medium mt-2">
            플랫폼 이용을 위한 기업 프로필 정보를 수정하고, 거버넌스 원장 연동을 위한 보안 옵션을 관리합니다.
          </p>
        </div>
        <button 
          onClick={handleSave}
          disabled={isSaving}
          className="flex items-center gap-2 px-8 py-4 bg-slate-900 text-white text-sm font-black uppercase tracking-widest rounded-2xl hover:bg-blue-600 transition-all shadow-xl shadow-slate-200 disabled:opacity-50"
        >
          {isSaving ? <RefreshCcw size={18} className="animate-spin" /> : <Save size={18} />}
          {isSaving ? '처리 중...' : '변경 사항 저장'}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-10">
        
        {/* 왼쪽 섹션: 기업 프로필 및 보안 (2개 열 차지) */}
        <div className="lg:col-span-2 space-y-10">
          
          {/* 1. 기업 프로필 설정 섹션 */}
          <section className="bg-white p-8 rounded-[32px] border border-slate-200 shadow-sm space-y-8">
            <div className="flex items-center gap-3 border-b border-slate-50 pb-4">
              <div className="w-10 h-10 rounded-xl bg-blue-50 flex items-center justify-center text-blue-600">
                <Building2 size={20} />
              </div>
              <h2 className="text-xl font-black text-slate-800 tracking-tight">기업 프로필 정보</h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="space-y-2">
                <label className="text-xs font-black text-slate-400 uppercase tracking-widest ml-1">회사명</label>
                <div className="relative">
                  <Building2 className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-300" size={18} />
                  <input 
                    type="text" 
                    defaultValue={userContext.companyName}
                    className="w-full pl-12 pr-4 py-3.5 bg-slate-50 border-none rounded-2xl text-sm font-bold text-slate-900 focus:ring-2 focus:ring-blue-500/20 transition-all outline-none"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-xs font-black text-slate-400 uppercase tracking-widest ml-1">사업자등록번호</label>
                <div className="relative text-slate-400 cursor-not-allowed">
                  <Lock className="absolute left-4 top-1/2 -translate-y-1/2" size={18} />
                  <input 
                    type="text" 
                    disabled
                    value={userContext.registrationNo}
                    className="w-full pl-12 pr-4 py-3.5 bg-slate-100 border-none rounded-2xl text-sm font-bold outline-none"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-xs font-black text-slate-400 uppercase tracking-widest ml-1">대표자명</label>
                <div className="relative">
                  <UserCheck className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-300" size={18} />
                  <input 
                    type="text" 
                    defaultValue={userContext.repName}
                    className="w-full pl-12 pr-4 py-3.5 bg-slate-50 border-none rounded-2xl text-sm font-bold text-slate-900 focus:ring-2 focus:ring-blue-500/20 transition-all outline-none"
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-xs font-black text-slate-400 uppercase tracking-widest ml-1">이메일 계정</label>
                <div className="relative">
                  <Mail className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-300" size={18} />
                  <input 
                    type="email" 
                    defaultValue={userContext.email}
                    className="w-full pl-12 pr-4 py-3.5 bg-slate-50 border-none rounded-2xl text-sm font-bold text-slate-900 focus:ring-2 focus:ring-blue-500/20 transition-all outline-none"
                  />
                </div>
              </div>
              <div className="space-y-2 md:col-span-2">
                <label className="text-xs font-black text-slate-400 uppercase tracking-widest ml-1">대표 연락처</label>
                <div className="relative">
                  <Phone className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-300" size={18} />
                  <input 
                    type="text" 
                    defaultValue={userContext.contact}
                    className="w-full pl-12 pr-4 py-3.5 bg-slate-50 border-none rounded-2xl text-sm font-bold text-slate-900 focus:ring-2 focus:ring-blue-500/20 transition-all outline-none"
                  />
                </div>
              </div>
            </div>
          </section>

          {/* 2. 시스템 및 보안 설정 섹션 */}
          <section className="bg-white p-8 rounded-[32px] border border-slate-200 shadow-sm space-y-8">
            <div className="flex items-center gap-3 border-b border-slate-50 pb-4">
              <div className="w-10 h-10 rounded-xl bg-emerald-50 flex items-center justify-center text-emerald-600">
                <ShieldCheck size={20} />
              </div>
              <h2 className="text-xl font-black text-slate-800 tracking-tight">시스템 보안 및 API 관리</h2>
            </div>

            <div className="space-y-6">
              {/* API 키 관리 */}
              <div className="p-6 bg-slate-900 rounded-3xl text-white space-y-4 shadow-xl">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Key size={18} className="text-emerald-400" />
                    <span className="text-xs font-black uppercase tracking-widest text-slate-400">거버넌스 연동 API 인증 키</span>
                  </div>
                  <span className="px-2 py-0.5 bg-emerald-500/20 text-emerald-400 text-[10px] font-black rounded uppercase border border-emerald-500/30">Live Mode</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="flex-1 font-mono text-[11px] bg-white/5 p-4 rounded-xl border border-white/10 break-all leading-relaxed text-slate-300">
                    {apiKey}
                  </div>
                  <button 
                    onClick={copyApiKey}
                    className="p-4 bg-white/10 rounded-xl hover:bg-white/20 transition-colors shrink-0"
                  >
                    <Copy size={20} />
                  </button>
                </div>
                <p className="text-[10px] text-slate-500 font-medium">
                  * 위 키는 협력사 시스템과의 다이렉트 데이터 연동(WORM Ledger Sync)을 위해 사용됩니다. 외부 노출에 주의하십시오.
                </p>
              </div>

              {/* 보안 옵션 토글 */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                <div className="p-5 border border-slate-100 rounded-2xl flex items-center justify-between group hover:border-blue-100 transition-all">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-slate-50 flex items-center justify-center text-slate-400 group-hover:text-blue-500">
                      <ShieldCheck size={20} />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-slate-800">2차 인증 (MFA)</p>
                      <p className="text-[10px] text-slate-400 font-medium">로그인 시 OTP 추가 보안</p>
                    </div>
                  </div>
                  <button 
                    onClick={() => setMfaEnabled(!mfaEnabled)}
                    className={cn(
                      "w-12 h-6 rounded-full transition-all relative",
                      mfaEnabled ? "bg-emerald-500" : "bg-slate-200"
                    )}
                  >
                    <div className={cn(
                      "absolute top-1 w-4 h-4 bg-white rounded-full transition-all shadow-sm",
                      mfaEnabled ? "left-7" : "left-1"
                    )} />
                  </button>
                </div>

                <div className="p-5 border border-slate-100 rounded-2xl flex items-center justify-between group hover:border-blue-100 transition-all cursor-pointer">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl bg-slate-50 flex items-center justify-center text-slate-400 group-hover:text-blue-500">
                      <Lock size={20} />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-slate-800">비밀번호 변경</p>
                      <p className="text-[10px] text-slate-400 font-medium">주기적인 보안 갱신 권장</p>
                    </div>
                  </div>
                  <ExternalLink size={16} className="text-slate-300" />
                </div>
              </div>
            </div>
          </section>
        </div>

        {/* 오른쪽 섹션: [원청 전용] 협력사 계정 관리 */}
        <div className="space-y-10">
          {isBuyer ? (
            <section className="bg-slate-50 p-8 rounded-[32px] border border-slate-200 shadow-inner h-full space-y-6">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow-lg shadow-blue-200">
                  <Users size={20} />
                </div>
                <div>
                  <h2 className="text-lg font-black text-slate-800 tracking-tight">협력사 계정 관리</h2>
                  <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest mt-0.5">Supplier Admin Control</p>
                </div>
              </div>

              <div className="space-y-3">
                {suppliers.map((s) => (
                  <div key={s.id} className="p-4 bg-white rounded-2xl border border-slate-100 shadow-sm flex items-center justify-between group hover:shadow-md transition-all">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-lg bg-slate-100 flex items-center justify-center text-slate-400 text-xs font-black">
                        T{s.tier}
                      </div>
                      <div>
                        <p className="text-sm font-bold text-slate-900">{s.name}</p>
                        <p className="text-[10px] text-slate-400 font-medium">{s.manager} 담당자</p>
                      </div>
                    </div>
                    <span className={cn(
                      "px-2 py-1 rounded-md text-[9px] font-black uppercase border",
                      s.status === 'Active' ? "bg-emerald-50 text-emerald-600 border-emerald-100" : "bg-slate-100 text-slate-400 border-slate-200"
                    )}>
                      {s.status === 'Active' ? '활성' : '정지'}
                    </span>
                  </div>
                ))}
              </div>

              <button className="w-full py-4 bg-white border border-slate-200 rounded-2xl text-xs font-black text-slate-500 uppercase tracking-widest hover:bg-slate-100 transition-all flex items-center justify-center gap-2">
                <Users size={14} /> 전체 계정 상세 보기
              </button>
              
              <div className="p-4 bg-blue-50 rounded-2xl border border-blue-100 space-y-2">
                <p className="text-[11px] font-bold text-blue-800 flex items-center gap-1.5">
                  <AlertTriangle size={14} /> 관리자 유의사항
                </p>
                <p className="text-[10px] text-blue-700 leading-relaxed font-medium">
                  협력사 계정을 정지할 경우, 해당 기업의 PCF 데이터 제출 및 거버넌스 원장 연동이 즉시 중단됩니다.
                </p>
              </div>
            </section>
          ) : (
            /* 협력사 유저일 경우 노출되는 안내 영역 */
            <section className="bg-slate-900 p-8 rounded-[32px] text-white h-full flex flex-col justify-center items-center text-center space-y-6">
              <div className="w-16 h-16 rounded-2xl bg-white/10 flex items-center justify-center text-blue-400">
                <ShieldCheck size={32} />
              </div>
              <div className="space-y-2">
                <h3 className="text-xl font-black tracking-tight">안전한 데이터 보호</h3>
                <p className="text-slate-400 text-xs font-medium leading-relaxed">
                  하청사의 모든 원시 데이터는<br />
                  WORM 엔진에 의해 암호화되며,<br />
                  관리자 설정은 정기적으로 보호됩니다.
                </p>
              </div>
              <div className="flex items-center gap-2 text-emerald-400 text-[10px] font-black uppercase tracking-[0.2em]">
                <CheckCircle2 size={14} /> Security Verified
              </div>
            </section>
          )}
        </div>

      </div>
    </div>
  );
}
