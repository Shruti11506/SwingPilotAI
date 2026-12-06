/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ['class'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Every colour is a CSS variable so the palette lives in one place
        // (src/index.css) and stays consistent across charts and tables.
        base: 'hsl(var(--base) / <alpha-value>)',
        surface: {
          DEFAULT: 'hsl(var(--surface) / <alpha-value>)',
          raised: 'hsl(var(--surface-raised) / <alpha-value>)',
          sunken: 'hsl(var(--surface-sunken) / <alpha-value>)',
        },
        line: {
          DEFAULT: 'hsl(var(--line) / <alpha-value>)',
          strong: 'hsl(var(--line-strong) / <alpha-value>)',
        },
        content: {
          DEFAULT: 'hsl(var(--content) / <alpha-value>)',
          muted: 'hsl(var(--content-muted) / <alpha-value>)',
          faint: 'hsl(var(--content-faint) / <alpha-value>)',
        },
        bull: 'hsl(var(--bull) / <alpha-value>)',
        bear: 'hsl(var(--bear) / <alpha-value>)',
        caution: 'hsl(var(--caution) / <alpha-value>)',
        accent: {
          DEFAULT: 'hsl(var(--accent) / <alpha-value>)',
          deep: 'hsl(var(--accent-deep) / <alpha-value>)',
          soft: 'hsl(var(--accent-soft) / <alpha-value>)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'SFMono-Regular', 'monospace'],
      },
      fontSize: {
        // A dense scale: a trading workstation shows more, not bigger.
        '2xs': ['0.6875rem', { lineHeight: '1.05rem' }],
        xs: ['0.78125rem', { lineHeight: '1.2rem' }],
        sm: ['0.875rem', { lineHeight: '1.4rem' }],
        base: ['0.9375rem', { lineHeight: '1.5rem' }],
        lg: ['1.0625rem', { lineHeight: '1.6rem' }],
        xl: ['1.3125rem', { lineHeight: '1.75rem' }],
        '2xl': ['1.625rem', { lineHeight: '2rem' }],
      },
      borderRadius: {
        DEFAULT: '0.5rem',
        md: '0.625rem',
        lg: '0.75rem',
        xl: '1rem',
      },
      boxShadow: {
        sm: '0 1px 2px 0 hsl(140 18% 35% / 0.06)',
        DEFAULT: '0 1px 3px 0 hsl(140 18% 35% / 0.08), 0 1px 2px -1px hsl(140 18% 35% / 0.06)',
        md: '0 4px 12px -2px hsl(140 18% 35% / 0.12), 0 2px 4px -2px hsl(140 18% 35% / 0.08)',
      },
      spacing: {
        sidebar: '16rem',
        'sidebar-collapsed': '3.25rem',
        topbar: '3.25rem',
      },
    },
  },
  plugins: [],
}
