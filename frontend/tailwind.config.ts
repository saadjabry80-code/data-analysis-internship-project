import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: { DEFAULT: "#0a0b0e", raised: "#101217", panel: "#13151b", hover: "#1a1d25" },
        line: { DEFAULT: "#22252e", strong: "#2e323d" },
        ink: { DEFAULT: "#e8e9ed", muted: "#9096a5", faint: "#5f6573" },
        gold: { DEFAULT: "#d4a537", soft: "#d4a53722" },
        electric: { DEFAULT: "#3d7bff", soft: "#3d7bff22" },
        violet: { DEFAULT: "#9b7bff", soft: "#9b7bff22" },
        pos: "#2dd4bf", neg: "#f87171", neu: "#94a3b8",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      fontSize: { "2xs": ["0.6875rem", { lineHeight: "1rem" }] },
      borderRadius: { xl: "0.875rem" },
      keyframes: { "fade-in": { from: { opacity: "0", transform: "translateY(4px)" }, to: { opacity: "1", transform: "none" } } },
      animation: { "fade-in": "fade-in .25s ease-out both" },
    },
  },
  plugins: [],
};
export default config;
