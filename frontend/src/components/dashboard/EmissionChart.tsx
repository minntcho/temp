'use client';

import React from 'react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  TooltipProps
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
      <div className="bg-white p-3 shadow-lg rounded-xl border border-slate-100 ring-4 ring-slate-50">
        <p className="text-[10px] font-black text-slate-400 uppercase tracking-[0.15em] mb-1">{label}</p>
        <p className="text-sm font-black text-slate-900">
          {payload[0].value?.toLocaleString()} <span className="text-[10px] text-blue-500 font-bold ml-1">tCO2eq</span>
        </p>
      </div>
    );
  }
  return null;
};

export function EmissionChart() {
  return (
    <Card className="border-none shadow-subtle rounded-2xl bg-white overflow-hidden">
      <CardHeader className="pb-2">
        <CardTitle className="text-lg font-bold text-slate-800 tracking-tight">공급망 탄소 배출 현황</CardTitle>
        <p className="text-xs text-slate-400 font-medium">전체 티어별 월간 누적 탄소 발자국 현황</p>
      </CardHeader>
      <CardContent className="h-[300px] w-full pt-4">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data}
            margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
          >
            <defs>
              <linearGradient id="colorEmissions" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#0047BB" stopOpacity={0.1}/>
                <stop offset="95%" stopColor="#0047BB" stopOpacity={0}/>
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
