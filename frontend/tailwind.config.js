/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        cyber: {
          bg: "#070913",
          surface: "#0d1224",
          border: "#1e2949",
          cyan: "#22d3ee",
          fuchsia: "#e879f9",
          violet: "#8b5cf6",
        },
      },
    },
  },
  plugins: [],
};
