/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        gold: {
          100: '#FDF6DF',
          200: '#F7E5AE',
          300: '#EFCE76',
          400: '#E3B448',
          500: '#CFA032',
          600: '#AD801F',
          700: '#855E13',
          800: '#5C400D',
          900: '#3B2807',
        },
        obsidian: {
          800: '#16171B',
          900: '#0D0E12',
          950: '#07080A',
        },
      },
      fontFamily: {
        serif: [
          'Didot',
          '"Bodoni MT"',
          '"Playfair Display"',
          'Georgia',
          '"Songti SC"',
          'STSong',
          'serif',
        ],
        sans: [
          'Inter',
          '-apple-system',
          'BlinkMacSystemFont',
          '"PingFang SC"',
          '"Microsoft YaHei"',
          'sans-serif',
        ],
        mono: ['"JetBrains Mono"', '"SF Mono"', 'Menlo', 'monospace'],
      },
      boxShadow: {
        gold: '0 0 28px rgba(212, 175, 55, 0.22)',
        'gold-strong': '0 0 40px rgba(227, 180, 72, 0.42)',
      },
    },
  },
  plugins: [],
};
