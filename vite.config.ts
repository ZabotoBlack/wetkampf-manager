import path from 'path';
import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => {
    const env = loadEnv(mode, '.', '');
    return {
      server: {
        port: 3000,
        host: '0.0.0.0',
        proxy: {
          '/auth': 'http://127.0.0.1:8000',
          '/scores': 'http://127.0.0.1:8000',
          '/competitions': 'http://127.0.0.1:8000',
          '/clubs': 'http://127.0.0.1:8000',
          '/teams': 'http://127.0.0.1:8000',
          '/gymnasts': 'http://127.0.0.1:8000',
          '/roles': 'http://127.0.0.1:8000',
          '/permissions': 'http://127.0.0.1:8000',
          '/users': 'http://127.0.0.1:8000',
          '/rankings': 'http://127.0.0.1:8000',
        }
      },
      plugins: [react()],
      define: {
        'process.env.API_KEY': JSON.stringify(env.GEMINI_API_KEY),
        'process.env.GEMINI_API_KEY': JSON.stringify(env.GEMINI_API_KEY)
      },
      resolve: {
        alias: {
          '@': path.resolve(__dirname, '.'),
        }
      }
    };
});
