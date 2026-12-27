import React from "react";

interface BrandMarkProps {
  className?: string;
}

export const BrandMark: React.FC<BrandMarkProps> = ({ className = "h-9 w-9" }) => (
  <svg
    viewBox="0 0 40 40"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
    aria-hidden="true"
  >
    <rect
      x="2"
      y="2"
      width="36"
      height="36"
      rx="9"
      fill="#20231F"
      stroke="#20231F"
      strokeWidth="2"
    />
    <path
      d="M11 14.5L20 9.5L29 14.5V25.5L20 30.5L11 25.5V14.5Z"
      fill="#3457E8"
      stroke="#F5F2EA"
      strokeWidth="1.6"
      strokeLinejoin="round"
    />
    <path
      d="M11 14.5L20 19.5L29 14.5M20 19.5V30.5"
      stroke="#F5F2EA"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <circle cx="20" cy="19.5" r="3.2" fill="#C7EF52" stroke="#20231F" strokeWidth="1.2" />
    <circle cx="29" cy="14.5" r="2.2" fill="#FF784F" />
  </svg>
);
