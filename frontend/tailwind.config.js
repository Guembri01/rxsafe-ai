/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Brand surfaces (dark mode primary)
        surface: {
          0: '#070a13',
          1: '#0b1020',
          2: '#0f172a',
          3: '#1e293b',
          4: '#334155',
        },
        // Existing clinical/safety green palette (kept for backwards compat)
        clinical: {
          50: '#f0fdf4', 100: '#dcfce7', 200: '#bbf7d0', 300: '#86efac',
          400: '#4ade80', 500: '#22c55e', 600: '#16a34a', 700: '#15803d',
          800: '#166534', 900: '#14532d', 950: '#052e16',
        },
        // AI accent — used for "powered by AI" signals
        ai: {
          50:  '#f5f3ff', 100: '#ede9fe', 200: '#ddd6fe', 300: '#c4b5fd',
          400: '#a78bfa', 500: '#8b5cf6', 600: '#7c3aed', 700: '#6d28d9',
          800: '#5b21b6', 900: '#4c1d95',
        },
        // Severity (DDI)
        severity: {
          contraindicated: '#ef4444',
          major:           '#f97316',
          moderate:        '#eab308',
          minor:           '#3b82f6',
        },
        // Polypharmacy risk band
        risk: {
          low:      '#10b981',
          moderate: '#f59e0b',
          high:     '#f97316',
          critical: '#dc2626',
        },
      },
      boxShadow: {
        'glow-ai':   '0 0 32px -6px rgba(139, 92, 246, 0.55)',
        'glow-risk': '0 0 24px -6px rgba(239, 68, 68, 0.45)',
        'glow-ok':   '0 0 24px -6px rgba(16, 185, 129, 0.45)',
        'elev-1':    '0 1px 2px rgb(0 0 0 / 0.6), 0 1px 4px rgb(0 0 0 / 0.4)',
        'elev-2':    '0 8px 24px -8px rgb(0 0 0 / 0.6)',
      },
      backgroundImage: {
        'gradient-ai':       'linear-gradient(135deg, #8b5cf6 0%, #0ea5e9 100%)',
        'gradient-ai-soft':  'linear-gradient(135deg, rgba(139,92,246,0.15) 0%, rgba(14,165,233,0.15) 100%)',
        'gradient-risk':     'linear-gradient(135deg, #f97316 0%, #ef4444 100%)',
        'gradient-surface':  'linear-gradient(180deg, #0f172a 0%, #0b1020 100%)',
      },
      keyframes: {
        shimmer: {
          '0%':   { backgroundPosition: '-1000px 0' },
          '100%': { backgroundPosition: '1000px 0' },
        },
        'pulse-glow': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(139,92,246,0.4)' },
          '50%':      { boxShadow: '0 0 0 12px rgba(139,92,246,0)' },
        },
      },
      animation: {
        shimmer: 'shimmer 2.4s linear infinite',
        'pulse-glow': 'pulse-glow 2.5s ease-in-out infinite',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}
