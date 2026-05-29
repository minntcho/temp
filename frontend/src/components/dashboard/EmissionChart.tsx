'use client';

import React, { useEffect, useState } from 'react';
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { GitCompareArrows } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  DEMO_EMISSION_COMPARISON_SERIES,
  EmissionComparisonPoint,
  buildEmissionComparisonSummary,
  buildEmissionDeltaReasons,
  formatSignedTco2e,
} from './emissionComparisonModel';

interface EmissionChartProps {
  series?: EmissionComparisonPoint[];
}

const CustomTooltip = ({ active, payload, label }: any) => {
  if (active && payload && payload.length) {
    const point = payload[0]?.payload;

    return (
      <div className="min-w-[220px] rounded-xl border border-slate-100 bg-white p-3 shadow-lg ring-4 ring-slate-50">
        <p className="mb-2 text-[10px] font-black uppercase tracking-[0.15em] text-slate-400">{label}</p>
        <div className="space-y-1.5 text-xs font-bold">
          <div className="flex justify-between gap-6 text-slate-500">
            <span>Initial auto</span>
            <span className="text-slate-900">{point.initial_tco2e.toLocaleString()} tCO2e</span>
          </div>
          <div className="flex justify-between gap-6 text-slate-500">
            <span>After review</span>
            <span className="text-blue-700">{point.applied_tco2e.toLocaleString()} tCO2e</span>
          </div>
          <div className="flex justify-between gap-6 text-slate-500">
            <span>Delta</span>
            <span className={point.delta_tco2e > 0 ? 'text-red-600' : point.delta_tco2e < 0 ? 'text-emerald-600' : 'text-slate-500'}>
              {formatSignedTco2e(point.delta_tco2e)}
            </span>
          </div>
        </div>
      </div>
    );
  }

  return null;
};

export function EmissionChart({ series = DEMO_EMISSION_COMPARISON_SERIES }: EmissionChartProps) {
  const [isMounted, setIsMounted] = useState(false);
  const chartData = series;
  const summary = buildEmissionComparisonSummary(chartData);
  const topReasons = buildEmissionDeltaReasons(chartData);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  return (
    <Card className="overflow-hidden rounded-2xl border-none bg-white shadow-subtle">
      <CardHeader className="flex flex-row items-start justify-between gap-6 pb-2">
        <div>
          <div className="flex items-center gap-2">
            <GitCompareArrows className="h-5 w-5 text-blue-600" />
            <CardTitle className="text-lg font-bold tracking-tight text-slate-800">
              공급망 탄소 배출 현황
            </CardTitle>
          </div>
          <p className="mt-1 text-xs font-medium text-slate-400">
            자동 산출값과 관리자 검토 반영 후 값을 월별로 비교합니다.
          </p>
        </div>
        <div className="flex flex-wrap justify-end gap-2">
          <Badge variant="outline" className="rounded-full border-slate-100 bg-slate-50 px-3 py-1 text-[10px] font-black uppercase tracking-widest text-slate-500">
            {summary.changedQueueItemCount} queue changes
          </Badge>
          <Badge variant="outline" className="rounded-full border-blue-100 bg-blue-50 px-3 py-1 text-[10px] font-black uppercase tracking-widest text-blue-700">
            latest {formatSignedTco2e(summary.latestDelta)}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-5 pt-4">
        <div className="h-[300px] w-full min-w-0">
          {isMounted ? (
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <ComposedChart
                data={chartData}
                margin={{ top: 10, right: 8, left: -18, bottom: 0 }}
              >
              <defs>
                <linearGradient id="initialEmissionFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#94a3b8" stopOpacity={0.16} />
                  <stop offset="95%" stopColor="#94a3b8" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
              <XAxis
                dataKey="month_label"
                axisLine={false}
                tickLine={false}
                tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 600 }}
                dy={10}
              />
              <YAxis
                yAxisId="emission"
                axisLine={false}
                tickLine={false}
                tick={{ fontSize: 11, fill: '#94a3b8', fontWeight: 600 }}
              />
              <YAxis yAxisId="delta" orientation="right" hide domain={['dataMin - 10', 'dataMax + 10']} />
              <Tooltip content={<CustomTooltip />} cursor={{ stroke: '#e2e8f0', strokeWidth: 1 }} />
              <Legend
                verticalAlign="top"
                height={30}
                iconType="circle"
                wrapperStyle={{ fontSize: 11, fontWeight: 800, color: '#64748b' }}
              />
              <Area
                yAxisId="emission"
                type="monotone"
                name="Initial auto"
                dataKey="initial_tco2e"
                stroke="#94a3b8"
                strokeDasharray="5 5"
                strokeWidth={2}
                fill="url(#initialEmissionFill)"
                fillOpacity={1}
                animationDuration={800}
              />
              <Line
                yAxisId="emission"
                type="monotone"
                name="After review"
                dataKey="applied_tco2e"
                stroke="#0047BB"
                strokeWidth={3}
                dot={{ r: 3, strokeWidth: 2, fill: '#ffffff' }}
                activeDot={{ r: 5 }}
                animationDuration={800}
              />
              <Bar
                yAxisId="delta"
                name="Delta"
                dataKey="delta_tco2e"
                barSize={18}
                fill="#22c55e"
                radius={[5, 5, 0, 0]}
                animationDuration={800}
              />
              </ComposedChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full w-full rounded-xl bg-slate-50" />
          )}
        </div>

        <div className="grid gap-3 border-t border-slate-50 pt-4 lg:grid-cols-[0.9fr_1.1fr]">
          <div>
            <div className="text-[11px] font-black uppercase tracking-[0.14em] text-slate-400">
              Latest month
            </div>
            <div className="mt-2 flex items-end gap-3">
              <span className="text-3xl font-black tracking-tight text-slate-900">
                {summary.latestApplied.toLocaleString()}
              </span>
              <span className="pb-1 text-xs font-black uppercase tracking-widest text-slate-400">tCO2e</span>
            </div>
            <p className="mt-1 text-xs font-bold text-slate-400">
              Initial {summary.latestInitial.toLocaleString()} tCO2e → after review {formatSignedTco2e(summary.latestDelta)}
            </p>
          </div>

          <div className="space-y-2">
            <div className="text-[11px] font-black uppercase tracking-[0.14em] text-slate-400">
              Top change drivers
            </div>
            {topReasons.map((reason) => (
              <div key={`${reason.month}-${reason.queue_item_id}`} className="grid grid-cols-[64px_1fr_auto] items-center gap-3 rounded-xl border border-slate-100 bg-slate-50/50 px-3 py-2">
                <span className="text-xs font-black text-slate-500">{reason.month_label}</span>
                <div className="min-w-0">
                  <div className="truncate text-xs font-black text-slate-800">{reason.queue_item_id} · {reason.label}</div>
                  <div className="mt-0.5 truncate text-[10px] font-bold uppercase tracking-wider text-slate-400">{reason.policy}</div>
                </div>
                <span className={reason.delta_tco2e > 0 ? 'text-xs font-black text-red-600' : 'text-xs font-black text-emerald-600'}>
                  {formatSignedTco2e(reason.delta_tco2e)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
