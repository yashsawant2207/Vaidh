export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        serif: ['Newsreader', 'Georgia', 'Cambria', 'Times New Roman', 'serif'],
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
      },
      colors: {
        canvas: '#FAF9F6',
        ink: {
          DEFAULT: '#111827',
          muted: '#4B5563',
          subtle: '#6B7280',
        },
        vaidh: {
          navy: '#1E3A8A',
          navyHover: '#172E6E',
          crest: '#0F172A',
          border: '#E5E7EB',
          cardBorder: '#E2E4E9',
        },
      },
      boxShadow: {
        card: '0 1px 2px rgba(15, 23, 42, 0.03)',
        panel: '0 2px 8px rgba(15, 23, 42, 0.04)',
      },
    },
  },
  plugins: [],
}
