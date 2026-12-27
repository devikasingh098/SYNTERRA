import React from "react";

export type StudioBadgeVariant =
  | "lime"
  | "cobalt"
  | "tangerine"
  | "stone"
  | "dark"
  | "white";

interface StatusBadgeProps {
  label: string;
  variant?: StudioBadgeVariant;
  mono?: boolean;
  dot?: boolean;
}

const VARIANT_CLASSES: Record<StudioBadgeVariant, string> = {
  lime: "bg-[#C7EF52] text-[#20231F] border-[#20231F]",
  cobalt: "bg-[#3457E8] text-[#FFFFFF] border-[#20231F]",
  tangerine: "bg-[#FF784F] text-[#20231F] border-[#20231F]",
  stone: "bg-[#E9E7DF] text-[#20231F] border-[#20231F]",
  dark: "bg-[#20231F] text-[#F5F2EA] border-[#20231F]",
  white: "bg-[#FFFFFF] text-[#20231F] border-[#20231F]",
};

const DOT_CLASSES: Record<StudioBadgeVariant, string> = {
  lime: "bg-[#20231F]",
  cobalt: "bg-[#C7EF52]",
  tangerine: "bg-[#20231F]",
  stone: "bg-[#5A5D55]",
  dark: "bg-[#C7EF52]",
  white: "bg-[#3457E8]",
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  label,
  variant = "stone",
  mono = false,
  dot = true,
}) => {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border-[1.5px] px-2.5 py-0.5 text-[11px] font-semibold tracking-tight ${
        VARIANT_CLASSES[variant]
      } ${mono ? "font-mono" : ""}`}
    >
      {dot && (
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${DOT_CLASSES[variant]}`} />
      )}
      {label}
    </span>
  );
};
