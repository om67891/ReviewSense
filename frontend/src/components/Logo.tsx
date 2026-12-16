import React from "react";
import type { MarketplaceId } from "@/lib/api";

interface LogoProps {
  variant?: "full" | "icon" | "mono";
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function ReviewSenseLogo({ variant = "full", size = "md", className = "" }: LogoProps) {
  const iconSizes = {
    sm: "h-7 w-7",
    md: "h-8 w-8",
    lg: "h-10 w-10",
  };
  const textSizes = {
    sm: "text-base",
    md: "text-lg",
    lg: "text-xl",
  };

  const isMono = variant === "mono";

  return (
    <span className={`inline-flex items-center gap-2 select-none ${className}`}>
      <svg
        viewBox="0 0 36 36"
        fill="none"
        aria-hidden="true"
        className={`${iconSizes[size]} shrink-0`}
      >
        <path
          d="M4 8.5C4 5.73858 6.23858 3.5 9 3.5H27C29.7614 3.5 32 5.73858 32 8.5V22.5C32 25.2614 29.7614 27.5 27 27.5H13.6L7 33V27.5H9C6.23858 27.5 4 25.2614 4 22.5V8.5Z"
          fill={isMono ? "currentColor" : "#145343"}
          fillOpacity={isMono ? 0.85 : 1}
        />
        <path
          d="M11.8 15.6L16 19.8L24.5 11.2"
          stroke="#FFFFFF"
          strokeWidth="2.9"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {variant !== "icon" && (
        <span className={`${textSizes[size]} font-semibold tracking-tight text-ink`}>
          Review<span className={isMono ? "opacity-80" : "text-primary font-bold"}>Sense</span>
        </span>
      )}
    </span>
  );
}

export const MARKETPLACE_META: Record<
  MarketplaceId,
  {
    id: MarketplaceId;
    name: string;
    shortName: string;
    domain: string;
    tagline: string;
    exampleUrl: string;
  }
> = {
  amazon_in: {
    id: "amazon_in",
    name: "Amazon India",
    shortName: "Amazon",
    domain: "amazon.in",
    tagline: "Page 1 preview locally",
    exampleUrl: "https://www.amazon.in/dp/B0D812G7FL",
  },
  flipkart: {
    id: "flipkart",
    name: "Flipkart",
    shortName: "Flipkart",
    domain: "flipkart.com",
    tagline: "Live reviews supported",
    exampleUrl: "https://www.flipkart.com/redmi-note-14-pro-5g-titan-black-128-gb/p/itm901beaf85e746?pid=MOBH89EKJNVD8N2Y",
  },
  myntra: {
    id: "myntra",
    name: "Myntra",
    shortName: "Myntra",
    domain: "myntra.com",
    tagline: "Live reviews supported",
    exampleUrl: "https://www.myntra.com/tshirts/hrx-by-hrithik-roshan/hrx-by-hrithik-roshan-men-teal-printed-t-shirt/2275365/buy",
  },
  meesho: {
    id: "meesho",
    name: "Meesho",
    shortName: "Meesho",
    domain: "meesho.com",
    tagline: "CSV or paste import",
    exampleUrl: "https://www.meesho.com/trendy-kurti/p/czpvm",
  },
};

export function MarketplaceEmblem({
  marketplace,
  className = "h-8 w-8",
}: {
  marketplace: MarketplaceId | string;
  className?: string;
}) {
  if (marketplace === "amazon_in") {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect width="36" height="36" rx="8" fill="#FFFFFF" />
        <path
          d="M12.2 19.2C12.2 15.8 14.9 13.7 18.2 13.7C21.3 13.7 23.2 15.4 23.2 18.1V22.6M23.2 18.4C20.5 18.1 15.1 18.4 15.1 21C15.1 22.5 16.5 23.3 18.2 23.3C20.4 23.3 22 22.1 23.2 20.6"
          stroke="#0F172A"
          strokeWidth="2.3"
          strokeLinecap="round"
        />
        <path d="M9.5 25.5C14.3 28.8 21.8 28.8 26.8 25.2" stroke="#F59E0B" strokeWidth="2.3" strokeLinecap="round" />
        <path d="M24.4 24.3L27.1 25L26.2 27.6" stroke="#F59E0B" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (marketplace === "flipkart") {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="6" y="10" width="24" height="21" rx="4" fill="#FACC15" />
        <path d="M13 10V8.5C13 6.567 14.567 5 16.5 5H19.5C21.433 5 23 6.567 23 8.5V10" stroke="#2563EB" strokeWidth="2" />
        <path d="M19.8 14.5H17.8C16.5 14.5 16 15.2 16 16.4V25.5M14.2 19H19.4" stroke="#1D4ED8" strokeWidth="2.8" strokeLinecap="round" />
      </svg>
    );
  }
  if (marketplace === "myntra") {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect width="36" height="36" rx="8" fill="#FFFFFF" />
        <path d="M6.5 25L11.2 11.5L16.5 20.5" stroke="#EC4899" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M19.5 20.5L24.8 11.5L29.5 25" stroke="#F97316" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M13.5 17.5L18 23.5L22.5 17.5" stroke="#DB2777" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (marketplace === "meesho") {
    return (
      <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
        <rect x="4" y="4" width="28" height="28" rx="8" fill="#580B42" />
        <path
          d="M10.5 22V14.5C10.5 13 11.8 12.2 13 13.1L18 17L23 13.1C24.2 12.2 25.5 13 25.5 14.5V22"
          stroke="#F472B6"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <text x="18" y="28" textAnchor="middle" fill="#FFFFFF" fontSize="6" fontWeight="600" fontFamily="Inter, sans-serif">
          meesho
        </text>
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 36 36" fill="none" aria-hidden="true" className={className}>
      <rect width="36" height="36" rx="8" fill="#EAF4F0" />
      <path d="M11 14H25M11 18.5H21M11 23H18" stroke="#145343" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}
