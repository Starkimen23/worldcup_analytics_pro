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
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"]
      },
      boxShadow: {
        glass: "0 24px 80px rgba(2, 8, 23, 0.32)",
        glow: "0 0 34px rgba(34, 211, 238, 0.18)",
        gold: "0 0 34px rgba(196, 168, 75, 0.18)"
      },
      backgroundImage: {
        "stadium-grid":
          "radial-gradient(circle at 18% 18%, rgba(37, 99, 235, 0.20), transparent 28%), radial-gradient(circle at 82% 12%, rgba(34, 211, 238, 0.16), transparent 24%), radial-gradient(circle at 70% 82%, rgba(45, 212, 111, 0.12), transparent 26%), linear-gradient(135deg, #07111f 0%, #0b1628 52%, #101d32 100%)"
      }
    }
  },
  plugins: []
};

export default config;
