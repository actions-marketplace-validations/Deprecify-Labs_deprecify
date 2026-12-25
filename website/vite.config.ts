import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';
import { dashboard, guide, pages } from './scripts/plugins.ts';

export default defineConfig({
  plugins: [react(), guide(), dashboard(), pages()],
  // The theme and the dashboard come from the Python package, one folder up.
  server: { fs: { allow: ['..'] } },
});
