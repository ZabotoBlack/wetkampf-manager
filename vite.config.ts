import path from 'path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(() => {
    return {
      server: {
        port: 3000,
        host: '127.0.0.1',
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
      resolve: {
        alias: {
          '@': path.resolve(__dirname, '.'),
        }
      }
    };
});
