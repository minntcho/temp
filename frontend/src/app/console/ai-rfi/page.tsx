'use client';

import React, { useState } from 'react';
import { 
  Bot, 
  AlertCircle, 
  CheckCircle2, 
  Clock, 
  Search, 
  Filter, 
  ArrowRight,
  Send,
  Edit3,
  ShieldAlert,
  Zap,
  Info,
  ChevronRight,
  BarChart2,
  Mail,
  History
} from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/components/ui/use-toast';
import { cn } from '@/lib/utils';

// Mock Data: 이상 탐지 리스트
const MOCK_ANOMALIES = [
  {
    id: 1,
    company: '알파메탈',
    product: '알루미늄 압연 (A5052)',
    anomalyType: '전력 할당 데이터 오차 폭등',
    reason: '전월 대비 단위 생산당 전력 소모량이 45% 증가했습니다. 할당 기준이 ISO 14067 기준인 "공정 기여도"가 아닌 "매출 비중"으로 입력된 것으로 추정됩니다.',
    confidence: 98,
    status: 'RFI_DRAFT_PENDING',
    date: '2026-06-01',
    impact: 'High'
  },
  {
    id: 2,
    company: 'K-Steel',
    product: '스테인리스 바',
    anomalyType: 'LNG 원단위 데이터 이상',
    reason: '공정 효율 대비 LNG 사용량이 비정상적으로 낮게 측정되었습니다. 보조 보일러 가동 데이터가 누락되었을 가능성이 큽니다.',
    confidence: 85,
    status: 'AI_REPLIED',
    date: '2026-05-30',
    impact: 'Medium'
  },
  {
    id: 3,
    company: '글로벌 케미칼',
    product: '양극재 용매 (NMP)',
    anomalyType: '자재 정규화 실패',
    reason: '입력된 자재명 "NMP-Refined-X"가 Rule-DB의 표준 명칭과 매칭되지 않습니다. AI Agent가 유사도를 분석 중입니다.',
    confidence: 72,
    status: 'RFI_DRAFT_PENDING',
    date: '2026-05-28',
    impact: 'Low'
  }
];

export default function AiRfiDeskPage() {
  const { toast } = useToast();
  const [selectedId, setSelectedId] = useState(1);
  const selectedAnomaly = MOCK_ANOMALIES.find(a => a.id === selectedId) || MOCK_ANOMALIES[0];
  
  const [rfiContent, setRfiRfiContent] = useState(
    `안녕하세요 ${selectedAnomaly.company} 담당자님,\n\nL-Energy ESG 관제 시스템 AI 분석 결과, 제출하신 이번 달 전력 할당 데이터가 ISO 14067 기준(물리적 할당)에 어긋나는 '매출 비중'으로 기입된 것으로 의심됩니다.\n\n공정 체류시간 및 기여도를 반영하여 다시 할당 후 재제출 부탁드립니다.\n\n[이상 탐지 근거]\n- 전월 대비 전력 사용 오차: +45.2%\n- AI 매칭 신뢰도: 98%\n- 권고 조치: 물리적 할당 방식(Physical Allocation) 적용`
  );

  const handleSendRfi = () => {
    toast({
      title: "RFI 발송 완료",
      description: `${selectedAnomaly.company} 담당자에게 AI 보완 요청이 전달되었습니다.`,
    });
  };

  return (
    <div className="max-w-[1600px] mx-auto py-10 px-6 lg:px-10 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="p-2 bg-indigo-600 rounded-xl text-white">
              <Bot className="w-6 h-6" />
            </div>
            <h2 className="text-3xl font-black text-slate-900 tracking-tight">AI 이상탐지 및 소명 데스크</h2>
          </div>
          <p className="text-sm text-slate-500 font-medium">공급망 데이터 무결성을 위해 AI Agent가 실시간으로 수치를 교차 검증합니다.</p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" className="rounded-full border-slate-200 font-bold gap-2">
            <History className="w-4 h-4" />
            검증 이력 보기
          </Button>
          <Button className="bg-indigo-600 hover:bg-indigo-700 text-white rounded-full px-6 font-black shadow-lg shadow-indigo-100">
            신규 검증 가동 (Manual)
          </Button>
        </div>
      </div>

      {/* 1. [상단 요약 KPI 카드 영역] */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="border-none shadow-subtle rounded-3xl bg-white overflow-hidden group">
          <CardContent className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="p-2 bg-red-50 text-red-500 rounded-lg group-hover:scale-110 transition-transform">
                <AlertCircle className="w-5 h-5" />
              </div>
              <Badge className="bg-red-500/10 text-red-600 border-none font-black text-[10px]">Action Required</Badge>
            </div>
            <p className="text-[11px] font-black text-slate-400 uppercase tracking-widest">미처리 AI 이상탐지</p>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-3xl font-black text-slate-900">3</span>
              <span className="text-sm font-bold text-slate-400">건</span>
            </div>
          </CardContent>
        </Card>

        <Card className="border-none shadow-subtle rounded-3xl bg-white overflow-hidden group">
          <CardContent className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="p-2 bg-green-50 text-green-500 rounded-lg group-hover:scale-110 transition-transform">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <Badge className="bg-green-500/10 text-green-600 border-none font-black text-[10px]">Verified</Badge>
            </div>
            <p className="text-[11px] font-black text-slate-400 uppercase tracking-widest">AI 자동 소명 완료</p>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-3xl font-black text-slate-900">12</span>
              <span className="text-sm font-bold text-slate-400">건</span>
            </div>
          </CardContent>
        </Card>

        <Card className="border-none shadow-subtle rounded-3xl bg-white overflow-hidden group">
          <CardContent className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="p-2 bg-blue-50 text-blue-500 rounded-lg group-hover:scale-110 transition-transform">
                <Clock className="w-5 h-5" />
              </div>
              <Badge className="bg-blue-500/10 text-blue-600 border-none font-black text-[10px]">Efficiency</Badge>
            </div>
            <p className="text-[11px] font-black text-slate-400 uppercase tracking-widest">평균 RFI 처리 시간</p>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-3xl font-black text-slate-900">1.2</span>
              <span className="text-sm font-bold text-slate-400">일</span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Main Content Area: Split View */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        
        {/* 2. [중단 리스트] AI가 잡아낸 이상 데이터 리스트 */}
        <div className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-lg font-black text-slate-800 tracking-tight px-2">탐지된 이상 징후 목록</h3>
            <div className="flex gap-2">
              <Button variant="ghost" size="icon" className="h-8 w-8 text-slate-400"><Search className="w-4 h-4" /></Button>
              <Button variant="ghost" size="icon" className="h-8 w-8 text-slate-400"><Filter className="w-4 h-4" /></Button>
            </div>
          </div>
          
          <div className="space-y-3">
            {MOCK_ANOMALIES.map((item) => (
              <div 
                key={item.id}
                onClick={() => setSelectedId(item.id)}
                className={cn(
                  "p-5 rounded-[24px] border transition-all duration-300 cursor-pointer relative overflow-hidden group",
                  selectedId === item.id 
                    ? "bg-white border-indigo-200 shadow-xl shadow-indigo-50 ring-2 ring-indigo-50" 
                    : "bg-white border-slate-100 hover:border-slate-200 hover:shadow-md"
                )}
              >
                <div className="flex justify-between items-start mb-3 relative z-10">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-sm font-black text-slate-900">{item.company}</span>
                      <Badge variant="outline" className="text-[9px] px-1.5 py-0 border-slate-200 text-slate-500 font-bold uppercase">{item.product}</Badge>
                    </div>
                    <h4 className="text-sm font-bold text-indigo-600">{item.anomalyType}</h4>
                  </div>
                  <div className="text-right">
                    <Badge className={cn(
                      "font-black text-[10px] px-2 py-0.5 border-none",
                      item.confidence >= 90 ? "bg-red-500 text-white" : "bg-amber-500 text-white"
                    )}>
                      신뢰도 {item.confidence}%
                    </Badge>
                    <p className="text-[10px] text-slate-400 mt-1 font-medium">{item.date}</p>
                  </div>
                </div>
                
                <p className="text-xs text-slate-500 leading-relaxed line-clamp-2 relative z-10">
                  {item.reason}
                </p>

                {selectedId === item.id && (
                  <div className="absolute right-0 top-0 h-full w-1.5 bg-indigo-600" />
                )}
                
                <div className="mt-4 flex items-center justify-between relative z-10">
                  <div className="flex items-center gap-1.5 text-[10px] font-black uppercase tracking-widest text-slate-400">
                    <ShieldAlert className="w-3 h-3" />
                    Status: {item.status === 'RFI_DRAFT_PENDING' ? '초안 대기 중' : '답변 검토 중'}
                  </div>
                  <ChevronRight className={cn("w-4 h-4 transition-transform", selectedId === item.id ? "text-indigo-600 translate-x-1" : "text-slate-300")} />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 3. [우측 패널] 핵심 킬러 기능: AI가 쓴 RFI 초안 검토창 */}
        <div className="lg:col-span-5">
          <Card className="border-none shadow-2xl rounded-[2.5rem] bg-slate-900 text-white sticky top-10 overflow-hidden">
            <div className="absolute top-0 right-0 p-8 opacity-5 pointer-events-none">
              <Zap className="w-40 h-40" />
            </div>
            
            <CardHeader className="p-8 pb-4">
              <div className="flex items-center gap-3 mb-2">
                <Badge className="bg-indigo-500/20 text-indigo-300 border-indigo-500/30 font-black text-[10px] px-2 py-0.5">
                  AI AGENT DRAFT
                </Badge>
                <div className="flex items-center gap-1 text-[10px] font-bold text-slate-400">
                  <Clock className="w-3 h-3" />
                  생성시간: 0.2초
                </div>
              </div>
              <CardTitle className="text-xl font-black tracking-tight flex items-center gap-2">
                보완 요청(RFI) 초안 검토
                <Edit3 className="w-4 h-4 text-indigo-400" />
              </CardTitle>
            </CardHeader>

            <CardContent className="p-8 pt-0 space-y-6">
              {/* 이상 징후 데이터 간략 요약 */}
              <div className="p-5 bg-white/5 rounded-[20px] border border-white/10 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest text-center">교차 검증 지표</span>
                  <BarChart2 className="w-4 h-4 text-indigo-400" />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-[9px] font-bold text-slate-500 uppercase">전월 할당량</p>
                    <p className="text-lg font-black tracking-tighter">8.42 tCO2eq</p>
                  </div>
                  <div>
                    <p className="text-[9px] font-bold text-slate-500 uppercase">금월 보고치</p>
                    <p className="text-lg font-black tracking-tighter text-red-400">12.23 tCO2eq</p>
                  </div>
                </div>
                <div className="pt-2">
                  <div className="flex justify-between text-[10px] font-bold mb-1.5">
                    <span className="text-slate-400 uppercase tracking-widest text-center">AI 탐지 확률</span>
                    <span className="text-indigo-400">High Confidence</span>
                  </div>
                  <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
                    <div className="h-full bg-indigo-500 w-[98%] rounded-full shadow-[0_0_10px_rgba(99,102,241,0.5)]" />
                  </div>
                </div>
              </div>

              {/* RFI 초안 편집 에디터 */}
              <div className="space-y-3">
                <div className="flex items-center gap-2 px-1">
                  <Mail className="w-4 h-4 text-indigo-400" />
                  <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest text-center">메시지 본문 (자동 완성됨)</span>
                </div>
                <textarea 
                  className="w-full h-64 bg-slate-800/50 border border-white/10 rounded-2xl p-5 text-sm leading-relaxed text-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500/50 transition-all scrollbar-hide resize-none"
                  value={rfiContent}
                  onChange={(e) => setRfiRfiContent(e.target.value)}
                />
              </div>

              {/* 발송 액션 버튼 */}
              <div className="grid grid-cols-2 gap-4 pt-2">
                <Button variant="ghost" className="rounded-xl border border-white/10 text-slate-400 font-bold hover:bg-white/5 hover:text-white">
                  임시 저장
                </Button>
                <Button 
                  onClick={handleSendRfi}
                  className="rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-black uppercase tracking-widest gap-2 shadow-xl shadow-indigo-900/40"
                >
                  <Send className="w-4 h-4" />
                  RFI 공식 발송
                </Button>
              </div>

              <div className="flex items-start gap-2 pt-2 px-1">
                <Info className="w-3.5 h-3.5 text-slate-500 mt-0.5" />
                <p className="text-[10px] text-slate-500 font-medium leading-normal">
                  발송 버튼을 누르면 협력사 담당자에게 알림톡과 메일이 전송되며, 거버넌스 원장에 '보완 요청(RFI)' 로그가 기록됩니다.
                </p>
              </div>
            </CardContent>
          </Card>
        </div>

      </div>
    </div>
  );
}
