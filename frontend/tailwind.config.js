/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["selector", '[data-theme="dark"]'],
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--bg)",
        surface: "var(--surface)",
        surface2: "var(--surface-2)",
        elevated: "var(--elevated)",
        line: "var(--border)",
        ink: "var(--text)",
        dim: "var(--text-dim)",
        accent: "var(--accent)",
        "accent-hover": "var(--accent-hover)",
        "accent-ink": "var(--accent-ink)",
        link: "var(--link)",
        userbubble: "var(--user-bubble)",
        danger: "var(--danger)",
      },
      boxShadow: { panel: "var(--shadow)" },
      fontFamily: { serif: ["var(--font-serif)"] },
    },
  },
  plugins: [require("@tailwindcss/typography")],
};
