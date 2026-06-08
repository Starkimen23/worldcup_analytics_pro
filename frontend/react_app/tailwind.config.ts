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
          950: "#07111f",
          900: "#0b1628",
          850: "#101d32",
          800: "#14243d",
          700: "#1E3A5F"
        },
        pitch: {
          500: "#2dd46f",
          600: "#16a34a"
        },
        cyan: {
          400: "#22d3ee",
          500: "#06b6d4"
        },
        gold: "#C4A84B",
        line: "rgba(148, 163, 184, 0.22)"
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
