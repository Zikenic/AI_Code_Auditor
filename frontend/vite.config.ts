import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const devApiToken = (process.env.AUDITOR_API_TOKEN || '').trim();

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        headers: devApiToken ? { 'X-API-Key': devApiToken } : undefined,
      },
    },
  },
});
