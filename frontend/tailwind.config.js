/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        serif: ['"Cormorant Garamond"', 'Georgia', 'serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      colors: {
        obsidian: {
          950: '#050509',
          900: '#0B0A0C',
          850: '#111015',
          800: '#18161E',
        },
        gold: {
          300: '#F5D08A',
          400: '#F3A340',
          500: '#D5A54A',
          600: '#A87B32',
          700: '#78551E',
        },
        ivory: '#F6F2EA',
        taupe: '#A6A1A0',
      },
    },
  },
  plugins: [],
}
