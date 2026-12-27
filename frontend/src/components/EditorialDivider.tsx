import React from "react";

interface EditorialDividerProps {
  index: string;
  title: string;
  subtitle?: string;
  rightSlot?: React.ReactNode;
}

export const EditorialDivider: React.FC<EditorialDividerProps> = ({
  index,
  title,
  subtitle,
  rightSlot,
}) => {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3 border-b-[1.5px] border-[#20231F] pb-3">
      <div className="flex flex-wrap items-baseline gap-3">
        <span className="rounded bg-[#20231F] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#C7EF52]">
          {index}
        </span>
        <h2 className="text-xl font-extrabold tracking-tight text-[#20231F] sm:text-2xl">
          {title}
        </h2>
        {subtitle && (
          <span className="text-xs font-medium text-[#5A5D55]">{subtitle}</span>
        )}
      </div>
      {rightSlot && <div className="shrink-0">{rightSlot}</div>}
    </div>
  );
};
