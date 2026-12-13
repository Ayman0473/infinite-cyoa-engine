import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "#0B0D11",
        surface: "#11141B",
        "surface-elevated": "#161A23",
        border: "#1E2430",
        "border-strong": "#2A3242",
        foreground: "#EDF0F7",
        muted: "#8C95A6",
        accent: {
          DEFAULT: "#6366F1",
          muted: "#4F46E5",
          cyan: "#22D3EE",
          emerald: "#10B981",
          amber: "#F59E0B",
          rose: "#F43F5E",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
