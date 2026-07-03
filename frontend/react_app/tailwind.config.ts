import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx,mdx}"
  ],
  theme: {
    extend: {
      colors: {
        command: {
          950: "rgb(var(--command-950) / <alpha-value>)",
          900: "rgb(var(--command-900) / <alpha-value>)",
          850: "rgb(var(--command-850) / <alpha-value>)",
          800: "rgb(var(--command-800) / <alpha-value>)",
          700: "rgb(var(--command-700) / <alpha-value>)"
        },
        pitch: {
          500: "rgb(var(--pitch-500) / <alpha-value>)",
          600: "rgb(var(--pitch-600) / <alpha-value>)"
        },
        cyan: {
          400: "rgb(var(--cyan-400) / <alpha-value>)",
          500: "rgb(var(--cyan-500) / <alpha-value>)"
        },
        gold: "rgb(var(--gold) / <alpha-value>)",
        line: "rgb(var(--line) / <alpha-value>)"
      },
      fontFamily: {
        sans: [
          "Inter",
          "SF Pro Display",
          "SF Pro Text",
          "Geist",
          "Manrope",
          "ui-sans-serif",
          "system-ui",
          "sans-serif"
        ],
        mono: ["SFMono-Regular", "Geist Mono", "ui-monospace", "monospace"]
      },
      boxShadow: {
        glass: "0 22px 60px rgba(15, 23, 42, 0.10)",
        glow: "0 18px 44px rgba(37, 99, 235, 0.16)",
        gold: "0 18px 44px rgba(212, 175, 55, 0.18)"
      },
      backgroundImage: {
        "stadium-grid":
          "linear-gradient(120deg, rgba(37, 99, 235, 0.10), rgba(6, 182, 212, 0.06) 42%, rgba(212, 175, 55, 0.10)), linear-gradient(180deg, #ffffff 0%, #f5f5f7 100%)"
      }
    }
  },
  plugins: []
};

export default config;
