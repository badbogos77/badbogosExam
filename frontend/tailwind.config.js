/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./index.html", "./src/**/*.{vue,js}"],
  theme: {
    extend: {
      colors: {
        primary: {
          50: "#eef2ff",
          100: "#e0e7ff",
          400: "#818cf8",
          500: "#6366f1",
          600: "#4f46e5",
          700: "#4338ca",
        },
        velog: {
          50:  "#e6f9f2",
          100: "#b3edda",
          200: "#80e1c2",
          300: "#4dd5aa",
          400: "#26cc99",
          500: "#12B886",
          600: "#0fa374",
          700: "#0c8d62",
          800: "#097750",
          900: "#06613e",
        },
      },
      boxShadow: {
        card:    "0 1px 3px rgba(0,0,0,.06), 0 1px 2px rgba(0,0,0,.04)",
        "card-lg": "0 4px 12px rgba(0,0,0,.08), 0 2px 4px rgba(0,0,0,.04)",
        "velog": "0 0 8px rgba(18,184,134,.15)",
      },
      fontFamily: {
        sans: ['"Noto Sans KR"', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
