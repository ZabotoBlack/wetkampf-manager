/** Tailwind is compiled at build time (was the runtime CDN script, which a strict
 *  Content Security Policy does not allow). Version 3.4 = what the CDN served. */
export default {
  content: ['./index.html', './*.tsx', './{components,views,services}/**/*.{ts,tsx}'],
  theme: { extend: {} },
  plugins: [],
};
