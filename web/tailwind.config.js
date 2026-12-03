/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#0B0F19',
        panel: '#151B2B',
        edge: '#1E293B',
        border: '#2A354D',
        text: '#F1F5F9',
        muted: '#94A3B8',
        accent: '#38BDF8',
      },
      fontFamily: {
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}
