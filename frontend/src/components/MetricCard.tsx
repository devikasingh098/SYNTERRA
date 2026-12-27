import React from "react";

interface MetricCardProps {
  label: string;
  value: string | number;
  meta: string;
  badge?: React.ReactNode;
  accentBar?: boolean;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  label,
  value,
  meta,
  badge,
  accentBar = false,
}) => {
  return (
    <div className="clinical-grid-surface relative overflow-hidden rounded-xl p-5">
      {accentBar && (
        <div className="absolute inset-x-0 top-0 h-0.5 bg-[#B8CC8A]" />
      )}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="min-w-0 text-[11px] font-semibold uppercase tracking-[0.06em] text-[#718078]">
          {label}
        </p>
        {badge}
      </div>
      <p className="mt-3 font-mono text-2xl font-semibold tracking-tight text-[#192D29]">
        {value}
      </p>
      <p className="mt-1.5 text-xs text-[#718078]">{meta}</p>
    </div>
  );
};
