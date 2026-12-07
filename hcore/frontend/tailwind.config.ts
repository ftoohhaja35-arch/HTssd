import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#0B1F3A",
        teal: {
          DEFAULT: "#0F766E",
          50: "#F0FDFA",
          100: "#CCFBF1",
        },
        ink: "#0F172A",
        muted: "#475569",
        line: "#E2E8F0",
        canvas: "#F3F6F5",
        ok: "#15803D",
        warn: "#B45309",
        danger: "#B91C1C",
      },
      fontFamily: {
        sans: ['"IBM Plex Sans Arabic"', '"IBM Plex Sans"', '"Noto Sans Arabic"', "system-ui", "sans-serif"],
      },
      maxWidth: { page: "1280px" },
    },
  },
  plugins: [],
};

export default config;
