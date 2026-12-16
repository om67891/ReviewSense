import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/features/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        canvas: "var(--rs-bg)",
        surface: "var(--rs-surface)",
        card: "var(--rs-card)",
        ink: "var(--rs-fg)",
        muted: "var(--rs-muted)",
        primary: "var(--rs-primary)",
        primaryBtn: "var(--rs-primary-btn)",
        primaryHover: "var(--rs-primary-hover)",
        primarySoft: "var(--rs-primary-soft)",
        positive: "var(--rs-positive)",
        positiveSoft: "var(--rs-positive-soft)",
        warning: "var(--rs-warning)",
        warningSoft: "var(--rs-warning-soft)",
        negative: "var(--rs-negative)",
        negativeSoft: "var(--rs-negative-soft)",
        neutral: "var(--rs-neutral)",
        neutralSoft: "var(--rs-neutral-soft)",
        borderSubtle: "var(--rs-border)",
      },
      boxShadow: {
        "card-sm": "var(--rs-shadow-sm)",
        "card-md": "var(--rs-shadow-md)",
      },
      borderRadius: {
        card: "14px",
        control: "10px",
      },
    },
  },
  plugins: [],
};

export default config;
