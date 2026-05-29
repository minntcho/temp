'use client';

import React from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const data = [
  { month: '1월', emissions: 400 },
  { month: '2월', emissions: 300 },
  { month: '3월', emissions: 550 },
  { month: '4월', emissions: 480 },
  { month: '5월', emissions: 700 },
  { month: '6월', emissions: 620 },
];

const CustomTooltip = ({ active, payload, label }: any) => {
  if (active && payload && payload.length) {
    return (
      <div className="rounded-xl border border-slate-100 bg-white p-3 shadow-lg ring-4 ring-slate-50">
        <p className="mb-1 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">{label}</p>
        <p className="text-sm font-black text-slate-900">
          {payload[0].value?.toLocaleString()} <span className="ml-1 text-[10px] font-bold text-blue-500">tCO2eq</span>
        </p>
      </div>
    );
  }
  return null;
};

export function EmissionChart() {
  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="pb-2">
        <CardTitle className="text-lg font-bold tracking-tight text-slate-800">공급망 탄소 배출 현황</CardTitle>
        <p className="text-xs font-medium text-slate-400">검토 업무 이후 확인하는 월간 누적 탄소 발자국 참고 지표</p>
      </CardHeader>
      <CardContent className="h-[300px] w-full pt-4">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data}
            margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
          >
            <defs>
              <linearGradient id="colorEmissions" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#0047BB" stopOpacity={0.1} />
                <stop offset="95%" stopColor="#0047BB" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
            <XAxis
              dataKey="month"
              axisLine={false}
              tickLine={false}
              tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 600 }}
              dy={10}
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 600 }}
            />
            <Tooltip content={<CustomTooltip />} cursor={{ stroke: '#e2e8f0', strokeWidth: 1 }} />
            <Area
              type="monotone"
              dataKey="emissions"
              stroke="#0047BB"
              strokeWidth={3}
              fillOpacity={1}
              fill="url(#colorEmissions)"
              animationDuration={1500}
            />
          </AreaChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
