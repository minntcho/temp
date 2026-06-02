'use client';

import React from 'react';
import { FileText } from 'lucide-react';

export default function MySubmissionsPage() {
  return (
    <div className="max-w-[1440px] mx-auto py-10 px-6 lg:px-10 min-h-[calc(100vh-80px)] flex items-center justify-center">
      <div className="bg-white border border-slate-200 rounded-[32px] p-12 shadow-sm max-w-2xl w-full text-center space-y-6">
        <div className="w-20 h-20 bg-slate-50 rounded-3xl flex items-center justify-center mx-auto mb-2 border border-slate-100 shadow-inner">
          <FileText size={40} className="text-slate-400" />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">나의 제출 이력</h1>
          <p className="text-slate-500 font-medium leading-relaxed">
            과거에 제출했던 PCF 데이터의 승인 상태와 이력을 한눈에 확인합니다.<br />
            효율적인 이력 관리와 데이터 재사용을 위한 아카이브 시스템을 준비 중입니다.
          </p>
        </div>
        <div className="pt-4">
          <span className="inline-flex items-center px-4 py-1.5 rounded-full bg-slate-100 text-slate-500 text-[11px] font-black uppercase tracking-widest border border-slate-200">
            Supplier History
          </span>
        </div>
      </div>
    </div>
  );
}
