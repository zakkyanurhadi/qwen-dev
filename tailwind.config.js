/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./static/**/*.html",
  ],
  theme: {
    extend: {
      fontFamily: {
        'Poppins': ['Poppins', 'ui-sans-serif', 'system-ui'],
      },
      colors: {
        blue: {
          600: '#2065fc',
          700: '#155dfc',
        },
        'page-bg': '#f3f5f9',
      },
      backgroundColor: {
        'page-bg': '#f3f5f9',
      },
    },
  },
  plugins: [],
}