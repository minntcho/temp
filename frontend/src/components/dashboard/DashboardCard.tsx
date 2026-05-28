'use client';

import { motion, useSpring, useTransform, animate } from 'framer-motion';
import { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { cn } from '@/lib/utils';

interface DashboardCardProps {
  title: string;
  value: number;
  unit?: string;
  icon: React.ReactNode;
  trend?: {
    value: number;
    isUp: boolean;
  };
  description?: string;
  className?: string;
  isLoading?: boolean;
}

export function DashboardCard({
  title,
  value,
  unit,
  icon,
  trend,
  description,
  className,
  isLoading = false
}: DashboardCardProps) {
  const [displayValue, setDisplayValue] = useState(0);

  useEffect(() => {
    if (!isLoading) {
      const controls = animate(0, value, {
        duration: 1.5,
        ease: "easeOut",
        onUpdate(latest) {
          setDisplayValue(latest);
        }
      });
      return () => controls.stop();
    }
  }, [value, isLoading]);

  if (isLoading) {
    return (
      <Card className={cn("shadow-subtle rounded-xl overflow-hidden", className)}>
        <CardContent className="p-6">
          <div className="flex justify-between items-start mb-4">
            <div className="h-4 w-24 bg-slate-100 animate-pulse rounded" />
            <div className="h-8 w-8 bg-slate-100 animate-pulse rounded-full" />
          </div>
          <div className="h-8 w-32 bg-slate-100 animate-pulse rounded mb-2" />
          <div className="h-4 w-40 bg-slate-100 animate-pulse rounded" />
        </CardContent>
      </Card>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <Card className={cn("shadow-subtle rounded-xl border-none bg-white transition-all hover:shadow-md", className)}>
        <CardContent className="p-6">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-sm font-medium text-slate-500 mb-1">{title}</p>
              <div className="flex items-baseline gap-1">
                <h3 className="text-2xl font-bold text-slate-900">
                  {displayValue.toLocaleString(undefined, { maximumFractionDigits: 1 })}
                </h3>
                {unit && <span className="text-sm text-slate-400 font-medium">{unit}</span>}
              </div>
            </div>
            <div className="p-2 bg-slate-50 rounded-lg text-primary">
              {icon}
            </div>
          </div>
          
          {(trend || description) && (
            <div className="mt-4 flex items-center gap-2">
              {trend && (
                <span className={cn(
                  "text-xs font-bold px-1.5 py-0.5 rounded",
                  trend.isUp ? "bg-red-50 text-red-600" : "bg-green-50 text-green-600"
                )}>
                  {trend.isUp ? '↑' : '↓'} {trend.value}%
                </span>
              )}
              {description && (
                <p className="text-xs text-slate-400 font-medium">{description}</p>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </motion.div>
  );
}
