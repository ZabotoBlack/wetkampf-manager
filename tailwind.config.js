/** Tailwind is compiled at build time (was the runtime CDN script, which a strict
 *  Content Security Policy does not allow). Version 3.4 = what the CDN served. */
export default {
  content: [
    './index.html',
    './App.tsx',
    './index.tsx',
    './components/**/*.{ts,tsx}',
    './views/**/*.{ts,tsx}',
    './context/**/*.{ts,tsx}',
    './services/**/*.{ts,tsx}',
    './constants.ts',
  ],
  theme: { extend: {} },
  plugins: [],
};
