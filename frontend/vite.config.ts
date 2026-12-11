import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// https://vitejs.dev/config/
export default defineConfig({
  base: process.env.VITE_BASE_PATH || '/',
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // The hosted tunnel hostname is supplied by run_portal.sh. Keep this
    // limited to the current tunnel host instead of accepting arbitrary hosts.
    allowedHosts: process.env.ERP_VITE_ALLOWED_HOST
      ? [process.env.ERP_VITE_ALLOWED_HOST]
      : [],
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
