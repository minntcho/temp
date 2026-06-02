'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import apiClient from '@/lib/api';
import { useToast } from '@/hooks/use-toast';

export function useApproval() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  const approveMutation = useMutation({
    mutationFn: (subId: number) => apiClient.post(`/api/governance/approve/${subId}`),
    onSuccess: () => {
      // 관련된 쿼리들을 모두 무효화 (대시보드와 결재함 모두)
      queryClient.invalidateQueries({ queryKey: ['submissions'] });
      queryClient.invalidateQueries({ queryKey: ['pcf-approvals'] });
      toast({ 
        title: '승인 완료', 
        description: '제출 데이터가 최종 승인되어 거버넌스 원장에 기록되었습니다.' 
      });
    },
    onError: (error: any) => {
      toast({
        variant: 'destructive',
        title: '승인 실패',
        description: error.response?.data?.detail || '승인 처리 중 문제가 발생했습니다.',
      });
    },
  });

  const rejectMutation = useMutation({
    mutationFn: ({ subId, reason }: { subId: number; reason: string }) =>
      apiClient.post(`/api/governance/reject/${subId}`, { reason }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['submissions'] });
      queryClient.invalidateQueries({ queryKey: ['pcf-approvals'] });
      queryClient.invalidateQueries({ queryKey: ['pcf-approval-stats'] });
      toast({
        title: '보완 요청 전송',
        description: '협력사에게 데이터 보완 요청이 전달되었습니다.',
      });
    },
    onError: (error: any) => {
      toast({
        variant: 'destructive',
        title: '반려 실패',
        description: error.response?.data?.detail || '보완 요청 처리 중 문제가 발생했습니다.',
      });
    },
  });

  return {
    approveMutation,
    rejectMutation,
  };
}
