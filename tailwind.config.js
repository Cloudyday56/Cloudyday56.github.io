/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#46301f",
        cream: "#fff6e6",
        sand: "#efdcc0",
        dusk: "#2a2438",
        honey: "#d98e32",
      },
      fontFamily: {
        sans: ["Montserrat", "sans-serif"],
      },
      keyframes: {
        fill: {from: {transform: "scaleX(0)"}},
        panel: {from: {opacity: "0", transform: "translateY(16px)"}},
      },
      animation: {
        fill: "fill 10s linear both",
        panel: "panel 0.35s ease-out",
      },
    },
  },
  plugins: [],
};
