'use client';

import React, { useState } from 'react';
import { useAuth } from '@/components/auth/AuthProvider';
import { DashboardCard } from '@/components/dashboard/DashboardCard';
import { EmissionChart } from '@/components/dashboard/EmissionChart';
import { BarChart3, ShieldCheck } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import apiClient from '@/lib/api';
import { LenergyAdvancedDashboard } from '@/components/dashboard/LenergyAdvancedDashboard';
import SupplierAdvancedDashboard from '@/components/dashboard/SupplierAdvancedDashboard';

export default function DashboardPage() {
  const { user } = useAuth();

  if (!user) {
    return (
      <div className="p-10 text-center font-medium text-slate-500 font-sans">
        인증 세션 확인 중...
      </div>
    );
  }

  return (
    <div className="max-w-[1440px] mx-auto">
      {/* ① 원청사(Tier 0) 전용: 어드밴스드 킬러 대시보드 (통합 관제 시스템) */}
      {user.tier_level === 0 && (
        <div className="py-10 px-6 lg:px-10">
          <LenergyAdvancedDashboard />
        </div>
      )}

      {/* ② 협력사(Tier 1, 2) 전용: 프리미엄 서플라이어 대시보드 */}
      {user.tier_level !== 0 && (
        <SupplierAdvancedDashboard tierLevel={user.tier_level} />
      )}
    </div>
  );
}
