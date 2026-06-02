'use client';

import React, { useState } from 'react';
import { 
  FileSignature, 
  ShieldCheck, 
  Globe, 
  FileText, 
  DownloadCloud, 
  Lock, 
  History, 
  CheckCircle2, 
  AlertCircle,
  FileCode,
  LayoutGrid,
  ChevronRight,
  Database,
  Search,
  ArrowRight,
  Zap
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/components/ui/use-toast';
import { cn } from '@/lib/utils';

// Mock Data: 승인 및 영구 동결 완료된 캠페인 리스트
const MOCK_CAMPAIGNS = [
  {
    id: 'CMP-2025-ANNUAL-001',
    name: 'EV-Pouch-Gen3 (Battery Cell)',
    volume: '100,000 Packs',
    status: 'ACCEPTED (Permanently Frozen)',
    quality: 'High',
    hash: '0x7f8e12a3b4c5d6e7f8g9h0i1j2k3l4m5',
    timestamp: '2026-05-18 14:22:05'
  },
  {
    id: 'CMP-2026-Q1-SUPPLY',
    name: 'Aluminum Casing (A-Series)',
    volume: '500 Tons',
    status: 'ACCEPTED (Permanently Frozen)',
    quality: 'Medium',
    hash: '0x1a2b3c4d5e6f7g8h9i0j1k2l3m4n5o6',
    timestamp: '2026-05-25 09:15:33'
  }
];

export default function ComplianceExportPage() {
  const { toast } = useToast();
  const [selectedId, setSelectedId] = useState('CMP-2025-ANNUAL-001');
  const [format, setFormat] = useState('CBAM'); // 'CBAM' | 'ISO' | 'GHG'
  const [exportStatus, setExportStatus] = useState<'IDLE' | 'VERIFYING' | 'CONVERTING' | 'COMPLETE'>('IDLE');

  const selectedCampaign = MOCK_CAMPAIGNS.find(c => c.id === selectedId) || MOCK_CAMPAIGNS[0];

  const handleExport = () => {
    setExportStatus('VERIFYING');
    
    // 로딩 시뮬레이션: 데이터 무결성 검증 -> XML 변환 -> 다운로드 완료
    setTimeout(() => {
      setExportStatus('CONVERTING');
      setTimeout(() => {
        setExportStatus('COMPLETE');
        toast({
          title: "리포트 생성 및 다운로드 완료",
          description: `${selectedCampaign.id}에 대한 ${format} 표준 리포트가 성공적으로 추출되었습니다.`,
        });
        // 3초 후 초기화
        setTimeout(() => setExportStatus('IDLE'), 3000);
      }, 1500);
    }, 1500);
  };

  const formats = [
    { 
      id: 'CBAM', 
      title: 'EU CBAM Declaration', 
      desc: 'XML/Excel 포맷 (EU 탄소국경조정제도 제출용)', 
      icon: Globe,
      color: 'text-blue-600'
    },
    { 
      id: 'ISO', 
      title: 'ISO 14067 Factsheet', 
      desc: 'PDF 포맷 (제3자 검증 및 공식 리포트용)', 
      icon: FileSignature,
      color: 'text-emerald-600'
    },
    { 
      id: 'GHG', 
      title: 'GHG Protocol Internal', 
      desc: 'CSV 포맷 (Scope 3 관리 및 내부 데이터 분석용)', 
      icon: Database,
      color: 'text-slate-600'
    }
  ];

  return (
    <div className="max-w-[1600px] mx-auto py-10 px-6 lg:px-10 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="p-2 bg-blue-600 rounded-xl text-white">
              <FileSignature className="w-6 h-6" />
            </div>
            <h2 className="text-3xl font-black text-slate-900 tracking-tight">글로벌 규제 대응 및 출력</h2>
          </div>
          <p className="text-sm text-slate-500 font-medium">검증이 완료된 공급망 데이터(WORM)를 글로벌 표준 규격에 맞춰 추출합니다.</p>
        </div>
        <div className="flex items-center gap-2 px-4 py-2 bg-green-50 rounded-full border border-green-100">
          <ShieldCheck className="w-3.5 h-3.5 text-green-600 fill-green-600" />
          <span className="text-[10px] font-black text-green-600 uppercase tracking-[0.2em]">WORM Archive Protocol Active</span>
        </div>
      </div>

      {/* 1. [상단 요약 KPI 카드 영역] */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="border-none shadow-subtle rounded-3xl bg-white group overflow-hidden">
          <CardContent className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="p-2 bg-orange-50 text-orange-500 rounded-lg group-hover:rotate-12 transition-transform">
                <AlertCircle className="w-5 h-5" />
              </div>
              <Badge className="bg-orange-500/10 text-orange-600 border-none font-black text-[10px]">Due Soon</Badge>
            </div>
            <p className="text-[11px] font-black text-slate-400 uppercase tracking-widest">규제 제출 대기 건수</p>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-3xl font-black text-slate-900">1</span>
              <span className="text-sm font-bold text-slate-400">건</span>
            </div>
          </CardContent>
        </Card>

        <Card className="border-none shadow-subtle rounded-3xl bg-white group overflow-hidden">
          <CardContent className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="p-2 bg-green-50 text-green-500 rounded-lg group-hover:rotate-12 transition-transform">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <Badge className="bg-green-500/10 text-green-600 border-none font-black text-[10px]">Audit Ready</Badge>
            </div>
            <p className="text-[11px] font-black text-slate-400 uppercase tracking-widest">검증 완료 스냅샷 (WORM)</p>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-3xl font-black text-slate-900">4</span>
              <span className="text-sm font-bold text-slate-400">건</span>
            </div>
          </CardContent>
        </Card>

        <Card className="border-none shadow-subtle rounded-3xl bg-white group overflow-hidden">
          <CardContent className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="p-2 bg-blue-50 text-blue-500 rounded-lg group-hover:rotate-12 transition-transform">
                <LayoutGrid className="w-5 h-5" />
              </div>
              <Badge className="bg-blue-500/10 text-blue-600 border-none font-black text-[10px]">Support Available</Badge>
            </div>
            <p className="text-[11px] font-black text-slate-400 uppercase tracking-widest">지원 규제 포맷</p>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-3xl font-black text-slate-900">3</span>
              <span className="text-sm font-bold text-slate-400">종</span>
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        {/* 2. [좌측 패널] 발행 대상 목록 */}
        <div className="lg:col-span-4 space-y-4">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-lg font-black text-slate-800 tracking-tight px-2">데이터 발행 대상</h3>
            <div className="relative">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input 
                type="text" 
                placeholder="ID 또는 제품 검색" 
                className="pl-9 pr-4 py-1.5 bg-slate-100/50 border-none rounded-full text-xs font-medium focus:outline-none focus:ring-2 focus:ring-blue-500/20 w-48"
              />
            </div>
          </div>
          
          <div className="space-y-3">
            {MOCK_CAMPAIGNS.map((camp) => (
              <div 
                key={camp.id}
                onClick={() => setSelectedId(camp.id)}
                className={cn(
                  "p-5 rounded-[24px] border transition-all duration-300 cursor-pointer relative overflow-hidden group",
                  selectedId === camp.id 
                    ? "bg-white border-blue-200 shadow-xl shadow-blue-50 ring-2 ring-blue-50" 
                    : "bg-white border-slate-100 hover:border-slate-200 hover:shadow-md"
                )}
              >
                <div className="flex justify-between items-start mb-2">
                  <Badge variant="outline" className="text-[9px] font-black text-slate-400 border-slate-200">{camp.id}</Badge>
                  <Badge className={cn(
                    "text-[9px] font-black border-none",
                    camp.quality === 'High' ? "bg-blue-500 text-white" : "bg-emerald-500 text-white"
                  )}>
                    DQR: {camp.quality}
                  </Badge>
                </div>
                <h4 className="text-sm font-black text-slate-900 group-hover:text-blue-600 transition-colors mb-1">{camp.name}</h4>
                <div className="flex items-center gap-1.5 text-[11px] font-bold text-slate-400">
                  <Database className="w-3 h-3" />
                  {camp.volume}
                </div>
                
                {selectedId === camp.id && (
                  <div className="absolute right-0 top-0 h-full w-1 bg-blue-600" />
                )}
                
                <div className="mt-4 flex items-center justify-between text-[10px] font-black uppercase tracking-widest text-emerald-500">
                  <div className="flex items-center gap-1">
                    <Lock className="w-3 h-3" />
                    Permanently Frozen
                  </div>
                  <ChevronRight className={cn("w-4 h-4 transition-transform", selectedId === camp.id ? "translate-x-1" : "opacity-0")} />
                </div>
              </div>
            ))}
          </div>

          <div className="p-5 bg-slate-50 rounded-[24px] border border-slate-100">
            <h4 className="text-xs font-black text-slate-500 uppercase tracking-widest mb-3 flex items-center gap-2">
              <History className="w-3.5 h-3.5" />
              최근 출력 이력
            </h4>
            <div className="space-y-2.5">
              {[1, 2].map(i => (
                <div key={i} className="flex items-center justify-between text-[11px] font-medium text-slate-400">
                  <span>EU-CBAM-REPORT-02{i}.xml</span>
                  <span>2일 전</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* 3. [우측 메인 패널] 규제 포맷 선택 및 출력 위저드 */}
        <div className="lg:col-span-8">
          <Card className="border-none shadow-2xl rounded-[3rem] bg-white overflow-hidden sticky top-10">
            <div className="bg-slate-900 p-8 text-white">
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-2 mb-2">
                    <Badge className="bg-blue-600 text-white border-none font-black text-[10px] px-2 py-0.5">WORM-VERIFIED</Badge>
                    <span className="text-[10px] font-bold text-slate-400 tracking-tighter">Audit Trail ID: #snap-20260518-abc123</span>
                  </div>
                  <h3 className="text-2xl font-black tracking-tight">{selectedCampaign.name}</h3>
                  <p className="text-sm text-slate-400 mt-1">이 리포트는 위변조가 불가능한 블록체인 원장 기반 데이터를 기반으로 자동 생성됩니다.</p>
                </div>
                <div className="text-right">
                  <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest mb-1">Final Hash</p>
                  <code className="text-[11px] bg-white/5 px-3 py-1.5 rounded-lg border border-white/10 text-blue-300 font-mono">
                    {selectedCampaign.hash.slice(0, 18)}...
                  </code>
                </div>
              </div>
            </div>

            <CardContent className="p-10 space-y-10">
              <div className="space-y-6">
                <h4 className="text-sm font-black text-slate-900 uppercase tracking-widest flex items-center gap-2">
                  <div className="w-1.5 h-1.5 bg-blue-600 rounded-full" />
                  출력 리포트 규격 선택
                </h4>
                
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  {formats.map((f) => (
                    <div 
                      key={f.id}
                      onClick={() => setFormat(f.id)}
                      className={cn(
                        "p-6 rounded-[28px] border-2 transition-all duration-300 cursor-pointer group flex flex-col items-center text-center",
                        format === f.id 
                          ? "border-blue-600 bg-blue-50/30 shadow-lg shadow-blue-100" 
                          : "border-slate-100 hover:border-slate-200"
                      )}
                    >
                      <div className={cn(
                        "p-4 rounded-2xl mb-4 group-hover:scale-110 transition-transform",
                        format === f.id ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-400"
                      )}>
                        <f.icon className="w-7 h-7" />
                      </div>
                      <h5 className="text-[13px] font-black text-slate-900 mb-1">{f.title}</h5>
                      <p className="text-[11px] text-slate-400 leading-tight font-medium">{f.desc}</p>
                      
                      {format === f.id && (
                        <div className="mt-4">
                          <CheckCircle2 className="w-5 h-5 text-blue-600 animate-in zoom-in" />
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-slate-50 rounded-3xl p-8 space-y-4 border border-slate-100">
                <div className="flex items-center justify-between text-sm font-bold text-slate-700">
                  <span>출력 옵션 요약</span>
                  <span className="text-blue-600 font-black">{format} Standard v2.1</span>
                </div>
                <div className="space-y-2">
                  {[
                    '하위 협력사(Tier-1/2) 배출량 자동 합산',
                    'Rule-DB AI 정규화 검증 로그 포함',
                    'ISO 14067 제3자 검증 대응 원본 해시 포함'
                  ].map((txt, i) => (
                    <div key={i} className="flex items-center gap-2 text-[12px] text-slate-500 font-medium">
                      <Zap className="w-3 h-3 text-blue-500 fill-blue-500" />
                      {txt}
                    </div>
                  ))}
                </div>
              </div>

              <div className="space-y-4">
                <Button 
                  onClick={handleExport}
                  disabled={exportStatus !== 'IDLE'}
                  className={cn(
                    "w-full h-16 rounded-[20px] text-lg font-black uppercase tracking-widest transition-all shadow-xl active:scale-[0.98]",
                    exportStatus === 'COMPLETE' 
                      ? "bg-emerald-600 hover:bg-emerald-700" 
                      : "bg-blue-600 hover:bg-blue-700"
                  )}
                >
                  {exportStatus === 'IDLE' && (
                    <div className="flex items-center gap-3">
                      <DownloadCloud className="w-6 h-6" />
                      {format} 보고서 생성 및 다운로드
                    </div>
                  )}
                  {exportStatus === 'VERIFYING' && (
                    <div className="flex items-center gap-3 animate-pulse">
                      <ShieldCheck className="w-6 h-6" />
                      데이터 무결성 검증 중...
                    </div>
                  )}
                  {exportStatus === 'CONVERTING' && (
                    <div className="flex items-center gap-3 animate-pulse">
                      <FileCode className="w-6 h-6" />
                      표준 XML 포맷 변환 중...
                    </div>
                  )}
                  {exportStatus === 'COMPLETE' && (
                    <div className="flex items-center gap-3">
                      <CheckCircle2 className="w-6 h-6" />
                      추출 완료! (다운로드됨)
                    </div>
                  )}
                </Button>
                
                <p className="text-center text-[11px] text-slate-400 font-bold uppercase tracking-tighter">
                  추출된 모든 리포트는 국세청 및 EU 관세청의 공식 서식 요건을 준수합니다.
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
