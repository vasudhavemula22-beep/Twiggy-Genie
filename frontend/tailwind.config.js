/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#FFF4EF',
          100: '#FFE6DA',
          200: '#FFC8B0',
          400: '#FB7950',
          500: '#F9572B',
          600: '#E24319',
          700: '#B83211',
        },
        cream: '#FFF9F2',
        ink: '#1F1916',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
