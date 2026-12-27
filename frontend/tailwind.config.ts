import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        studio: {
          cobalt: "#3457E8",
          tangerine: "#FF784F",
          lime: "#C7EF52",
          graphite: "#20231F",
          stone: "#E9E7DF",
          cream: "#F5F2EA",
          white: "#FFFFFF",
          muted: "#5A5D55",
        },
      },
      fontFamily: {
        sans: ["Manrope", "system-ui", "-apple-system", "sans-serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        editorial: "4px 4px 0px 0px #20231F",
        "editorial-sm": "2px 2px 0px 0px #20231F",
        "editorial-cobalt": "4px 4px 0px 0px #3457E8",
      },
    },
  },
  plugins: [],
} satisfies Config;
