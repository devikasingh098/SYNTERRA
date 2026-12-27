import React from "react";

interface EmptyStatePanelProps {
  title: string;
  description: string;
  icon: React.ReactNode;
  codeHint?: string;
  footerNote?: string;
}

export const EmptyStatePanel: React.FC<EmptyStatePanelProps> = ({
  title,
  description,
  icon,
  codeHint,
  footerNote,
}) => {
  return (
    <div className="studio-grid-bg flex flex-col items-center justify-center rounded-2xl border-[1.5px] border-dashed border-[#20231F] bg-[#FFFFFF] px-6 py-12 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-xl border-[1.5px] border-[#20231F] bg-[#C7EF52] text-[#20231F] shadow-editorial-sm">
        {icon}
      </div>
      <h3 className="mt-4 text-base font-bold tracking-tight text-[#20231F]">{title}</h3>
      <p className="mt-1.5 max-w-lg text-sm leading-relaxed text-[#5A5D55]">
        {description}
      </p>
      {codeHint && (
        <code className="mt-4 rounded-lg border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3.5 py-2 font-mono text-xs text-[#20231F]">
          {codeHint}
        </code>
      )}
      {footerNote && (
        <p className="mt-3 font-mono text-[11px] text-[#5A5D55]">{footerNote}</p>
      )}
    </div>
  );
};
