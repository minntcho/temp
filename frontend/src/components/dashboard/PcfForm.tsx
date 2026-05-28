'use client';

import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { zodResolver } from '@hookform/resolvers/zod';
import { motion } from 'framer-motion';
import { useForm } from 'react-hook-form';
import * as z from 'zod';
import { AlertCircle, Cpu, Info, Leaf, Lock } from 'lucide-react';
import apiClient from '@/lib/api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { useToast } from '@/hooks/use-toast';
import { cn } from '@/lib/utils';

const pcfFormSchema = z.object({
  reporting_month: z.string().min(1, '대상 월을 선택해 주세요.'),
  rawInputMaterial: z.string().min(1, '소재명을 입력해 주세요.'),
  totalFactoryPower: z.number().min(0.1, '전력 사용량은 0보다 커야 합니다.'),
  targetLineOutput: z.number().min(0.1, '대상 라인 생산량은 0보다 커야 합니다.'),
  totalFactoryOutput: z.number().min(0.1, '공장 총 생산량은 0보다 커야 합니다.'),
  lineRetentionTime: z.number().min(0.1, '라인 체류 시간은 0보다 커야 합니다.'),
  allocationMethod: z.string(),
});

type PcfFormValues = z.infer<typeof pcfFormSchema>;

interface PcfFormProps {
  initialMonth?: string;
}

export default function PcfForm({ initialMonth }: PcfFormProps) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [isValidating, setIsValidating] = useState(false);
  const [isRfiDialogOpen, setIsRfiDialogOpen] = useState(false);
  const [acknowledgedRfiKey, setAcknowledgedRfiKey] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
    watch,
    setValue,
  } = useForm<PcfFormValues>({
    resolver: zodResolver(pcfFormSchema),
    defaultValues: {
      reporting_month: '2024-05',
      rawInputMaterial: '',
      totalFactoryPower: 0,
      targetLineOutput: 0,
      totalFactoryOutput: 0,
      lineRetentionTime: 8,
      allocationMethod: 'PHYSICAL',
    },
  });

  const selectedMonth = watch('reporting_month');
  const rawInput = watch('rawInputMaterial');
  const monthOptions = Array.from(
    new Set(['2024-03', '2024-04', '2024-05', '2024-06', selectedMonth].filter(Boolean))
  );

  useEffect(() => {
    if (initialMonth) {
      setValue('reporting_month', initialMonth);
    }
  }, [initialMonth, setValue]);

  const { data: monthStatus } = useQuery({
    queryKey: ['monthStatus', selectedMonth],
    queryFn: async () => {
      const response = await apiClient.get(`/api/pcf/status/${selectedMonth}`);
      return response.data;
    },
    enabled: !!selectedMonth,
  });

  const isLocked = monthStatus?.status === 'SUBMITTED' || monthStatus?.status === 'ACCEPTED';
  const isRfiRequested = monthStatus?.status === 'RFI_REQUESTED';

  useEffect(() => {
    const rfiKey = monthStatus?.sub_id ? `${monthStatus.sub_id}:${monthStatus.rfi_reason || ''}` : null;
    if (isRfiRequested && rfiKey && acknowledgedRfiKey !== rfiKey) {
      setIsRfiDialogOpen(true);
      setAcknowledgedRfiKey(rfiKey);
    }
  }, [acknowledgedRfiKey, isRfiRequested, monthStatus?.rfi_reason, monthStatus?.sub_id]);

  const onSubmit = async (data: PcfFormValues, isFinalSubmit: boolean = true) => {
    if (isLocked) {
      toast({
        variant: 'destructive',
        title: '수정 불가',
        description: '이미 제출되었거나 승인된 데이터는 수정할 수 없습니다.',
      });
      return;
    }

    setIsValidating(true);
    try {
      const payload = {
        ...data,
        target_status: isFinalSubmit ? 'SUBMITTED' : 'DRAFT',
      };
      const response = await apiClient.post('/api/pcf/calculate', payload);
      const { validation_status, rfi_template, total_tco2eq } = response.data.data;

      if (isFinalSubmit && validation_status === 'FAIL') {
        toast({
          variant: 'destructive',
          title: 'AI 정규화 경고',
          description: rfi_template,
        });
      } else {
        toast({
          title: isFinalSubmit
            ? isRfiRequested
              ? '보완 데이터 재제출 성공'
              : '탄소 데이터 제출 성공'
            : '임시 저장 완료',
          description: `최종 배출량: ${total_tco2eq} tCO2eq`,
        });
      }

      queryClient.invalidateQueries({ queryKey: ['monthStatus', selectedMonth] });
      queryClient.invalidateQueries({ queryKey: ['submissions'] });
    } catch (error: any) {
      toast({
        variant: 'destructive',
        title: '오류 발생',
        description: error.response?.data?.detail || '제출 중 문제가 발생했습니다.',
      });
    } finally {
      setIsValidating(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.4 }}
    >
      <Card className="mx-auto max-w-3xl overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
        <CardHeader className="bg-slate-900 p-8 text-white">
          <div className="flex items-center justify-between gap-4">
            <div className="mb-2 flex items-center gap-3">
              <Leaf className="h-6 w-6 text-green-400" />
              <CardTitle className="text-2xl font-bold tracking-tight">
                탄소 배출 활동 데이터 입력
              </CardTitle>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {isLocked && (
                <Badge variant="destructive" className="gap-1.5 border-red-500/50 bg-red-500/20 px-3 py-1 text-red-300">
                  <Lock className="h-3 w-3" />
                  잠김
                </Badge>
              )}
              {isRfiRequested && (
                <Badge variant="outline" className="gap-1.5 border-amber-500/50 bg-amber-500/20 px-3 py-1 text-amber-300">
                  <AlertCircle className="h-3 w-3" />
                  보완 요청
                </Badge>
              )}
            </div>
          </div>
          <p className="text-sm text-slate-400">
            물리적 할당(Physical Allocation) 기준으로 PCF 데이터를 계산합니다.
          </p>
        </CardHeader>

        <CardContent className="p-8">
          <form className="space-y-6">
            <div className="mb-8 space-y-3 rounded-2xl border border-slate-100 bg-slate-50 p-5">
              <label className="text-sm font-black uppercase tracking-widest text-slate-500">
                대상 월 선택
              </label>
              <Select
                onValueChange={(value) => setValue('reporting_month', value)}
                value={selectedMonth}
              >
                <SelectTrigger className="h-12 w-full rounded-xl border-slate-200 bg-white font-bold text-slate-900 md:w-[240px]">
                  <SelectValue placeholder="대상 월 선택" />
                </SelectTrigger>
                <SelectContent>
                  {monthOptions.map((month) => (
                    <SelectItem key={month} value={month}>
                      {month}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              {isLocked && (
                <p className="mt-2 flex items-center gap-1.5 text-[11px] font-bold text-red-500">
                  <AlertCircle className="h-3.5 w-3.5" />
                  이미 제출 또는 승인된 월입니다. 데이터 수정이 잠겨 있습니다.
                </p>
              )}

              {isRfiRequested && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                  <div className="mb-1 flex items-center gap-2 font-black">
                    <AlertCircle className="h-4 w-4" />
                    보완 요청 사유
                  </div>
                  <p className="leading-relaxed">
                    {monthStatus?.rfi_reason ||
                      '원청사 검토자가 보완 요청을 등록했습니다. 입력값을 수정한 뒤 재제출해 주세요.'}
                  </p>
                </div>
              )}
            </div>

            <div className={cn('space-y-6 transition-all', isLocked && 'pointer-events-none opacity-40 grayscale')}>
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <label className="flex items-center gap-2 text-sm font-bold text-slate-700">
                    소재명
                    {rawInput && (
                      <div className="ai-pulse">
                        <span className="ai-pulse-dot" />
                        <span className="relative inline-flex h-2 w-2 rounded-full bg-blue-500" />
                      </div>
                    )}
                    <span className="text-[10px] font-black uppercase tracking-widest text-blue-500">
                      AI 정규화
                    </span>
                  </label>
                </div>
                <Input
                  className={`h-12 rounded-xl border-slate-200 text-base focus:ring-primary ${errors.rawInputMaterial ? 'border-red-500' : ''}`}
                  {...register('rawInputMaterial')}
                  placeholder="예: 알루미늄 잉곳, 구리 바"
                />
                {errors.rawInputMaterial && (
                  <p className="flex items-center gap-1 text-xs font-bold text-red-500">
                    <AlertCircle className="h-3 w-3" />
                    {errors.rawInputMaterial.message}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                <div className="space-y-2">
                  <label className="text-sm font-bold text-slate-700">공장 총 전력 사용량(MWh)</label>
                  <Input
                    type="number"
                    step="0.01"
                    className={`h-12 rounded-xl ${errors.totalFactoryPower ? 'border-red-500' : ''}`}
                    {...register('totalFactoryPower', { valueAsNumber: true })}
                  />
                  {errors.totalFactoryPower && (
                    <p className="text-xs font-bold text-red-500">{errors.totalFactoryPower.message}</p>
                  )}
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-bold text-slate-700">공장 총 생산량(ton)</label>
                  <Input
                    type="number"
                    step="0.1"
                    className={`h-12 rounded-xl ${errors.totalFactoryOutput ? 'border-red-500' : ''}`}
                    {...register('totalFactoryOutput', { valueAsNumber: true })}
                  />
                  {errors.totalFactoryOutput && (
                    <p className="text-xs font-bold text-red-500">{errors.totalFactoryOutput.message}</p>
                  )}
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-bold text-slate-700">대상 라인 생산량(ton)</label>
                  <Input
                    type="number"
                    step="0.1"
                    className={`h-12 rounded-xl ${errors.targetLineOutput ? 'border-red-500' : ''}`}
                    {...register('targetLineOutput', { valueAsNumber: true })}
                  />
                  {errors.targetLineOutput && (
                    <p className="text-xs font-bold text-red-500">{errors.targetLineOutput.message}</p>
                  )}
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-bold text-slate-700">라인 체류 시간(hour)</label>
                  <Input
                    type="number"
                    className="h-12 rounded-xl"
                    {...register('lineRetentionTime', { valueAsNumber: true })}
                  />
                </div>
              </div>

              <div className="flex gap-3 rounded-xl border border-slate-100 bg-slate-50 p-4">
                <Info className="mt-0.5 h-5 w-5 shrink-0 text-blue-500" />
                <p className="text-xs leading-relaxed text-slate-500">
                  입력 데이터는 Rule-DB 정책 검증과 AI 소재명 정규화를 거쳐 PCF 배출량으로 계산됩니다.
                </p>
              </div>

              <div className="flex gap-4">
                <Button
                  type="button"
                  variant="outline"
                  className="h-14 flex-1 rounded-xl text-lg font-bold"
                  onClick={handleSubmit((data) => onSubmit(data, false))}
                  disabled={isValidating || isLocked}
                >
                  임시 저장
                </Button>
                <Button
                  type="button"
                  className="h-14 flex-[2] rounded-xl text-lg font-bold shadow-lg shadow-blue-500/20 transition-all hover:scale-[1.01] active:scale-[0.99]"
                  disabled={isValidating || isLocked}
                  onClick={handleSubmit((data) => onSubmit(data, true))}
                >
                  {isValidating ? (
                    <span className="flex items-center gap-2">
                      <Cpu className="h-5 w-5 animate-spin" />
                      AI 검증 및 계산 중...
                    </span>
                  ) : isRfiRequested ? (
                    '보완 데이터 재제출'
                  ) : (
                    '최종 데이터 제출'
                  )}
                </Button>
              </div>
            </div>
          </form>
        </CardContent>
      </Card>

      <Dialog open={isRfiDialogOpen} onOpenChange={setIsRfiDialogOpen}>
        <DialogContent className="sm:max-w-[520px]">
          <DialogHeader>
            <DialogTitle>보완 요청이 도착했습니다</DialogTitle>
            <DialogDescription>
              아래 사유를 확인하고 입력값을 수정한 뒤 재제출하세요.
            </DialogDescription>
          </DialogHeader>
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900">
            {monthStatus?.rfi_reason || '원청사 검토자가 보완 요청을 등록했습니다.'}
          </div>
          <DialogFooter>
            <Button onClick={() => setIsRfiDialogOpen(false)}>
              확인하고 수정하기
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </motion.div>
  );
}
