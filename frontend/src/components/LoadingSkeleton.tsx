import React from "react";

export const LoadingSkeleton: React.FC = () => {
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading workspace telemetry">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="studio-panel rounded-2xl p-7 lg:col-span-7">
          <div className="h-4 w-36 rounded bg-[#E9E7DF]" />
          <div className="mt-5 h-12 w-4/5 rounded bg-[#E9E7DF]" />
          <div className="mt-3 h-4 w-2/3 rounded bg-[#F5F2EA]" />
          <div className="mt-8 grid grid-cols-3 gap-4">
            <div className="h-16 rounded-xl bg-[#F5F2EA]" />
            <div className="h-16 rounded-xl bg-[#F5F2EA]" />
            <div className="h-16 rounded-xl bg-[#F5F2EA]" />
          </div>
        </div>
        <div className="studio-panel-dark rounded-2xl p-7 lg:col-span-5">
          <div className="h-4 w-40 rounded bg-[#3A3E38]" />
          <div className="mt-6 h-20 w-32 rounded bg-[#3A3E38]" />
          <div className="mt-6 space-y-3">
            <div className="h-8 rounded bg-[#3A3E38]" />
            <div className="h-8 rounded bg-[#3A3E38]" />
          </div>
        </div>
      </div>
    </div>
  );
};
