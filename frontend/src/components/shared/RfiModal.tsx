'use client';

import React, { useState, useEffect } from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';

interface RfiModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmit: (reason: string) => void;
  targetId?: number;
  initialReason?: string;
  isPending?: boolean;
}

export default function RfiModal({
  isOpen,
  onClose,
  onSubmit,
  targetId,
  initialReason = '',
  isPending = false,
}: RfiModalProps) {
  const [reason, setReason] = useState(initialReason);

  useEffect(() => {
    if (isOpen) {
      setReason(initialReason);
    }
  }, [isOpen, initialReason]);

  const handleSubmit = () => {
    if (!reason.trim()) return;
    onSubmit(reason);
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-[520px] rounded-[24px] border-none shadow-2xl">
        <DialogHeader>
          <DialogTitle className="text-xl font-black tracking-tight text-slate-900">
            보완 요청 (RFI) 발송
          </DialogTitle>
          <DialogDescription className="text-slate-500 font-medium">
            선택한 협력사에게 데이터 보완을 요청합니다. 입력하신 사유는 해당 협력사의 대시보드에 직접 노출됩니다.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4 py-2">
          {targetId && (
            <div className="inline-flex items-center px-3 py-1 rounded-lg bg-slate-50 text-slate-500 text-[11px] font-black uppercase tracking-widest border border-slate-100">
              대상 제출건: #{targetId.toString().padStart(5, '0')}
            </div>
          )}
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            className="min-h-[160px] w-full resize-none rounded-2xl border border-slate-200 bg-slate-50/50 px-4 py-3 text-sm font-medium transition-all focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500/50"
            placeholder="예: Scope 2 전력 사용량 산출 근거가 누락되었습니다. 증빙 자료를 다시 첨부해 주세요."
          />
        </div>
        <DialogFooter className="gap-2 sm:gap-0">
          <Button 
            variant="ghost" 
            onClick={onClose}
            className="rounded-xl font-bold text-slate-400 hover:text-slate-600 hover:bg-slate-100"
          >
            취소
          </Button>
          <Button
            variant="destructive"
            onClick={handleSubmit}
            disabled={!reason.trim() || isPending}
            className="rounded-xl bg-orange-500 hover:bg-orange-600 text-white font-black uppercase tracking-widest px-6 shadow-lg shadow-orange-200 border-none"
          >
            {isPending ? '발송 중...' : '보완 요청 보내기'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
