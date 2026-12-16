import React from "react";
import { twMerge } from "tailwind-merge";

export function Card({
  children,
  className = "",
  subtle = false,
}: {
  children: React.ReactNode;
  className?: string;
  subtle?: boolean;
}) {
  return (
    <div
      className={twMerge(
        "rounded-card border border-borderSubtle p-5 shadow-card-sm transition-colors",
        subtle ? "bg-surface" : "bg-card",
        className
      )}
    >
      {children}
    </div>
  );
}

export function Button({
  children,
  variant = "secondary",
  size = "md",
  className = "",
  type = "button",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
}) {
  const variants = {
    primary: "bg-primaryBtn text-white hover:bg-primaryHover border border-transparent shadow-card-sm",
    secondary: "bg-card text-ink border border-borderSubtle hover:bg-surface shadow-card-sm",
    ghost: "bg-transparent text-muted hover:text-ink hover:bg-surface border border-transparent",
    danger: "bg-negativeSoft text-negative border border-negative/25 hover:bg-negative hover:text-white",
  };
  const sizes = {
    sm: "min-h-[38px] px-3.5 py-1.5 text-xs rounded-lg",
    md: "min-h-[42px] px-4 py-2 text-sm rounded-control",
    lg: "min-h-[46px] px-5 py-2.5 text-sm rounded-control",
  };
  return (
    <button
      type={type}
      className={twMerge(
        "inline-flex items-center justify-center gap-2 font-semibold transition-colors disabled:opacity-50 disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function Badge({
  children,
  tone = "neutral",
  className = "",
}: {
  children: React.ReactNode;
  tone?: "primary" | "positive" | "warning" | "negative" | "neutral";
  className?: string;
}) {
  const tones = {
    primary: "bg-primarySoft text-primary border-primary/20",
    positive: "bg-positiveSoft text-positive border-positive/25",
    warning: "bg-warningSoft text-warning border-warning/25",
    negative: "bg-negativeSoft text-negative border-negative/25",
    neutral: "bg-neutralSoft text-neutral border-borderSubtle",
  };
  return (
    <span
      className={twMerge(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        tones[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

export function formatAspectLabel(aspect: string): string {
  const map: Record<string, string> = {
    build_quality: "Build quality",
    fit_size: "Fit & size",
    material_fabric: "Fabric & material",
    shade_finish: "Shade & finish",
    value: "Value for money",
    battery: "Battery & charging",
    camera: "Camera",
    display: "Display & touch",
    performance: "Performance",
    heating: "Heating",
    audio: "Sound quality",
    design: "Design & looks",
    packaging: "Packaging",
    delivery: "Delivery",
    connectivity: "Connectivity",
  };
  return map[aspect] || aspect.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function formatCoverageBadge(band?: string): { label: string; tone: "positive" | "warning" | "neutral" | "primary" } {
  switch (band) {
    case "large":
      return { label: "Large sample (1,000+ reviews)", tone: "positive" };
    case "extensive":
      return { label: "Extensive sample (500–999 reviews)", tone: "positive" };
    case "larger":
      return { label: "Larger sample (100–499 reviews)", tone: "positive" };
    case "moderate":
      return { label: "Moderate sample (50–99 reviews)", tone: "primary" };
    case "small":
      return { label: "Small sample (10–49 reviews)", tone: "warning" };
    case "very_limited":
    default:
      return { label: "Very small sample (1–9 reviews)", tone: "warning" };
  }
}
