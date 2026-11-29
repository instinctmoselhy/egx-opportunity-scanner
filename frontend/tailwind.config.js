/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./app/**/*.{js,ts,jsx,tsx,mdx}', './components/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        terminal: '#0b1220',
        panel: '#111a2e',
        panel2: '#16213a',
        border: '#1e2d4a',
        up: '#16a34a',
        down: '#dc2626',
        amber: '#f59e0b',
      },
      fontFamily: { sans: ['system-ui', 'Segoe UI', 'Tahoma', 'Arial', 'sans-serif'] },
    },
  },
  plugins: [],
};
