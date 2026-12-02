/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Màu thương hiệu (đổi ở đây để đổi toàn app)
        brand: {
          50: '#FDF2F8',
          100: '#FCE4F1',
          200: '#F8C6E0',
          300: '#F097C6',
          400: '#E560A7',
          500: '#D82D8B',
          600: '#A50064',
          700: '#8A0054',
          800: '#6E0043',
          900: '#4D002F',
          // Sắc nhạt theo theme (định nghĩa trong src/index.css)
          soft: 'rgb(var(--brand-soft) / <alpha-value>)',
          softer: 'rgb(var(--brand-softer) / <alpha-value>)',
          line: 'rgb(var(--brand-line) / <alpha-value>)',
          fg: 'rgb(var(--brand-fg) / <alpha-value>)',
          accent: 'rgb(var(--brand-accent) / <alpha-value>)',
        },
        // Màu nền/chữ đổi theo sáng–tối: giá trị nằm trong src/index.css
        surface: 'rgb(var(--surface) / <alpha-value>)',
        card: 'rgb(var(--card) / <alpha-value>)',
        line: 'rgb(var(--line) / <alpha-value>)',
        ink: {
          DEFAULT: 'rgb(var(--ink) / <alpha-value>)',
          muted: 'rgb(var(--ink-muted) / <alpha-value>)',
          subtle: 'rgb(var(--ink-subtle) / <alpha-value>)',
        },
        // Chỉ dùng cho cảnh báo
        warn: {
          50: '#FFF4ED',
          100: '#FFE4D1',
          500: '#F2661F',
          600: '#D9480F',
          700: '#B53A0B',
        },
      },
      fontFamily: {
        sans: ['"Be Vietnam Pro"', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      keyframes: {
        bounceDot: {
          '0%, 80%, 100%': { transform: 'translateY(0)', opacity: '0.4' },
          '40%': { transform: 'translateY(-5px)', opacity: '1' },
        },
        flamePop: {
          '0%': { transform: 'scale(1)' },
          '40%': { transform: 'scale(1.35) rotate(-6deg)' },
          '100%': { transform: 'scale(1)' },
        },
        fadeUp: {
          from: { opacity: '0', transform: 'translateY(6px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        slideUp: {
          from: { transform: 'translateY(100%)' },
          to: { transform: 'translateY(0)' },
        },
      },
      animation: {
        'bounce-dot': 'bounceDot 1.2s infinite ease-in-out',
        'fade-up': 'fadeUp 0.25s ease-out',
        'flame-pop': 'flamePop 0.5s ease-out',
        'slide-up': 'slideUp 0.25s ease-out',
      },
    },
  },
  plugins: [],
};
