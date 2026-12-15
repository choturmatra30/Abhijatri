import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

declare const process: { env: Record<string, string | undefined> }; // Node's, without pulling @types/node into the app

// STAFF_API_PROXY=https://<api host> and STAFF_PATH=<secret> (both set by `make staff-live` from the untracked
// private.local): forward /api and /<secret>/enter to that API, and serve this local page under /<secret>/. The
// enter route sets the staff gate cookie on localhost, so the page can sign in with a real account and the
// cookies stay same-origin. The secret is never written into this file or the bundle.
const proxyTarget = process.env.STAFF_API_PROXY;
const staffPath = proxyTarget ? process.env.STAFF_PATH : undefined;
const forward = { target: proxyTarget, changeOrigin: true, secure: true };
const proxy = proxyTarget
  ? { '/api': forward, ...(staffPath ? { [`/${staffPath}/enter`]: forward } : {}) }
  : undefined;

// Separate app on its own port (Moderation spec 3.2; staff screens are a separate build, never part of the public
// app). Deployed, the API serves the bundle at its secret address (`make staff-bundle`, base ./).
export default defineConfig({
  base: staffPath ? `/${staffPath}/` : '/',
  plugins: [react()],
  server: { port: 5175, strictPort: true, proxy },
  preview: { port: 5175, strictPort: true },
});
