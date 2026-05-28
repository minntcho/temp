'use client';

import React from 'react';
import { useQuery } from '@tanstack/react-query';
import apiClient from '@/lib/api';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { TrendingDown, Factory, Truck } from 'lucide-react';

export default function RollupSummary({ productId }: { productId: number }) {
  const { data: rollup, isLoading } = useQuery({
    queryKey: ['rollup', productId],
    queryFn: async () => {
      const response = await apiClient.get(`/api/pcf/rollup/${productId}`);
      return response.data;
    }
  });

  if (isLoading) return null;

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <Card className="bg-gradient-to-br from-blue-500 to-blue-600 text-white">
        <CardContent className="pt-6">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-blue-100 text-sm font-medium">총 공급망 탄소 발자국</p>
              <h3 className="text-3xl font-bold mt-1">
                {rollup?.total_rollup_tco2eq?.toLocaleString()} <span className="text-lg">tCO2eq</span>
              </h3>
            </div>
            <TrendingDown className="w-8 h-8 opacity-20" />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="pt-6">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-slate-500 text-sm font-medium">본사 직접 배출 (Tier-0)</p>
              <h3 className="text-2xl font-bold mt-1 text-slate-800">
                12.4 <span className="text-sm">tCO2eq</span>
              </h3>
            </div>
            <Factory className="w-6 h-6 text-blue-500" />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="pt-6">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-slate-500 text-sm font-medium">공급망 간접 배출 (Tier-N)</p>
              <h3 className="text-2xl font-bold mt-1 text-slate-800">
                {(rollup?.total_rollup_tco2eq - 12.4).toFixed(2)} <span className="text-sm">tCO2eq</span>
              </h3>
            </div>
            <Truck className="w-6 h-6 text-green-500" />
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
