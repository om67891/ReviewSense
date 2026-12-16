"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Menu, Moon, Sun, X } from "lucide-react";
import { ReviewSenseLogo } from "@/components/Logo";
import { useTheme } from "@/components/ThemeProvider";

export type NavSection = "home" | "analyze" | "results" | "reviews" | "compare";

export function Header({
  active = "home",
  rightSlot,
}: {
  active?: NavSection;
  rightSlot?: React.ReactNode;
}) {
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  const links: Array<{ id: NavSection; label: string; href: string }> = [
    { id: "home", label: "Home", href: "/" },
    { id: "analyze", label: "Analyze", href: "/workspace?tab=analyze" },
    { id: "results", label: "Results", href: "/workspace?tab=results" },
    { id: "reviews", label: "Reviews", href: "/workspace?tab=reviews" },
    { id: "compare", label: "Compare", href: "/workspace?tab=compare" },
  ];

  return (
    <header className="sticky top-0 z-30 border-b border-borderSubtle/80 bg-canvas/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link href="/" className="shrink-0 rounded-lg focus-visible:outline-none">
          <ReviewSenseLogo size="sm" />
        </Link>

        <nav aria-label="Main navigation" className="hidden items-center gap-1 md:flex">
          {links.map((item) => {
            const isActive = active === item.id;
            return (
              <Link
                key={item.id}
                href={item.href}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-primarySoft text-primary"
                    : "text-muted hover:bg-surface hover:text-ink"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {rightSlot && <div className="hidden md:block">{rightSlot}</div>}

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
            title={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
            className="hidden md:inline-flex h-10 w-10 items-center justify-center rounded-lg border border-borderSubtle bg-card text-muted transition-colors hover:bg-surface hover:text-ink"
          >
            {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
          </button>

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav-menu"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-borderSubtle bg-card text-ink transition-colors hover:bg-surface md:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Collapsible Mobile Menu Drawer */}
      {mobileOpen && (
        <div
          id="mobile-nav-menu"
          className="border-t border-borderSubtle bg-canvas px-4 py-4 md:hidden"
        >
          <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
            {links.map((item) => {
              const isActive = active === item.id;
              return (
                <Link
                  key={item.id}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex min-h-[44px] items-center rounded-lg px-3.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-primarySoft text-primary"
                      : "text-ink hover:bg-surface"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>

          {rightSlot && <div className="mt-3 pt-3 border-t border-borderSubtle">{rightSlot}</div>}

          <div className="mt-3 pt-3 border-t border-borderSubtle flex items-center justify-between">
            <span className="text-xs font-medium text-muted">Appearance</span>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
              className="inline-flex min-h-[40px] items-center gap-2 rounded-lg border border-borderSubtle bg-surface px-3 py-1.5 text-xs font-medium text-ink"
            >
              {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
              <span>{theme === "light" ? "Dark mode" : "Light mode"}</span>
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
