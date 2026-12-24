import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';
import { fileURLToPath, URL } from 'node:url';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import type { Plugin } from 'vite';
import { fetchGuides, guidePageHtml, safeId } from './scripts/guide-html.mjs';
import { SHELL_GLOB } from './scripts/shell.mjs';

/**
 * Prerendered guides (#156, PF 19.2): after the build, dist/destinations/<id>/index.html holds each guide's
 * name and summary, so they show before JavaScript, fonts or the API arrive. The guides come from
 * PRERENDER_API_URL (the build's API); without it, or when it cannot be reached, pages are served by
 * the app alone as before. PRERENDER_REQUIRED=1 makes that a build failure.
 */
function prerenderGuides(apiBase: string | undefined, required: boolean): Plugin {
  return {
    name: 'abhijatri-prerender-guides',
    apply: 'build',
    async closeBundle() {
      if (!apiBase) {
        if (required) throw new Error('PRERENDER_REQUIRED is set but PRERENDER_API_URL is not');
        return;
      }
      const dist = fileURLToPath(new URL('./dist/', import.meta.url));
      try {
        const [html, guides] = await Promise.all([readFile(`${dist}index.html`, 'utf8'), fetchGuides(apiBase)]);
        let written = 0;
        for (const guide of guides) {
          if (!safeId(guide.id)) continue;
          await mkdir(`${dist}destinations/${guide.id}`, { recursive: true });
          await writeFile(`${dist}destinations/${guide.id}/index.html`, guidePageHtml(html, guide));
          written += 1;
        }
        console.log(`prerendered ${written} guide pages`);
      } catch (failure) {
        if (required) throw failure;
        console.warn(`guide pages not prerendered: ${failure instanceof Error ? failure.message : String(failure)}`);
      }
    },
  };
}

/**
 * Pages that load on demand (#233, App.tsx) and the addresses that open them. Opened directly, such an address
 * would find its page's code only after the app's first file had run: one more round trip on Slow 3G. The
 * build writes each page's files into index.html (`<meta name="abj-preload">`), and public/boot.js starts
 * them at once, beside the first file, on the matching address only; the guide address preloads nothing.
 */
const ROUTE_PRELOADS: { module: RegExp; paths: string[] }[] = [
  { module: /\/src\/components\/layout\/EntryLayout\.tsx$/, paths: ['/', '/guest', '/login', '/register', '/verify-email', '/forgot-password', '/reset-password'] },
  { module: /\/src\/pages\/GuestEntryPage\.tsx$/, paths: ['/guest'] },
  { module: /\/src\/pages\/OverviewPage\.tsx$/, paths: ['/overview'] },
  { module: /\/src\/pages\/DestinationsPage\.tsx$/, paths: ['/destinations'] },
  // #262: the cost planner's own files (the page and its cost card) start beside the first file on /planner.
  { module: /\/src\/pages\/PlannerPage\.tsx$/, paths: ['/planner'] },
];

interface BuiltChunk { type: 'chunk'; fileName: string; isEntry: boolean; facadeModuleId: string | null; imports: string[] }

function routePreloads(): Plugin {
  return {
    name: 'abhijatri-route-preloads',
    apply: 'build',
    transformIndexHtml: {
      order: 'post',
      handler(_html, ctx) {
        if (!ctx.bundle) return undefined;
        const chunks = Object.values(ctx.bundle).filter((output): output is BuiltChunk & typeof output => output.type === 'chunk') as unknown as BuiltChunk[];
        const byName = new Map(chunks.map((chunk) => [chunk.fileName, chunk]));
        const withImports = (start: string[]) => {
          const seen = new Set<string>();
          const todo = [...start];
          while (todo.length) {
            const file = todo.pop() as string;
            if (seen.has(file)) continue;
            seen.add(file);
            todo.push(...(byName.get(file)?.imports ?? []));
          }
          return seen;
        };
        const firstLoad = withImports(chunks.filter((chunk) => chunk.isEntry).map((chunk) => chunk.fileName));
        return ROUTE_PRELOADS.map(({ module, paths }) => {
          const page = chunks.find((chunk) => chunk.facadeModuleId && module.test(chunk.facadeModuleId.replace(/\\/g, '/')));
          if (!page) throw new Error(`route preload: no chunk for ${module}`);
          const files = [...withImports([page.fileName])].filter((file) => !firstLoad.has(file));
          return { tag: 'meta', attrs: { name: 'abj-preload', 'data-paths': paths.join(' '), content: files.map((file) => `/${file}`).join(' ') }, injectTo: 'head-prepend' as const };
        });
      },
    },
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const backendTarget = env.VITE_API_BASE_URL || 'http://localhost:8000';

  return {
    plugins: [
      react(),
      routePreloads(),
      // Installable PWA and offline shell (Gantt R12; Frontend-Implemented 5i). The worker is
      // src/sw.ts; caching rules live there. Disabled in `npm run dev` so development stays fast.
      VitePWA({
        strategies: 'injectManifest',
        srcDir: 'src',
        filename: 'sw.ts',
        registerType: 'prompt',
        injectRegister: false,
        injectManifest: {
          // App shell only: code, styles, boot assets and icons. Destination photos, self-hosted fonts,
          // prerendered guide pages and online-only pages are excluded (scripts/shell.mjs; PF 18.1, 19.3)
          // and cached at runtime in src/sw.ts so the precache stays within its budget (check-performance.mjs). Manifest icons are added
          // by the plugin itself (includeManifestIcons).
          ...SHELL_GLOB,
          maximumFileSizeToCacheInBytes: 1024 * 1024,
        },
        manifest: {
          id: '/',
          name: 'অভিযাত্রী · Abhijatri',
          short_name: 'অভিযাত্রী',
          description: 'বাংলাদেশ ভ্রমণের বাংলা-প্রথম সঙ্গী: গন্তব্য গাইড, সতর্কতা ও রিভিউ।',
          lang: 'bn',
          dir: 'ltr',
          start_url: '/',
          scope: '/',
          display: 'standalone',
          orientation: 'portrait',
          theme_color: '#f7f6f2',
          background_color: '#f7f6f2',
          categories: ['travel'],
          icons: [
            { src: '/icons/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
            { src: '/icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
            { src: '/icons/icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
          ],
        },
        devOptions: { enabled: false },
      }),
      prerenderGuides(env.PRERENDER_API_URL, env.PRERENDER_REQUIRED === '1'),
    ],
    resolve: {
      // shadcn/ui import alias: '@/components/ui/button' -> src/components/ui/button
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    build: {
      rolldownOptions: {
        output: {
          codeSplitting: {
            // Only the modules a group names: their shared dependencies (React, the router) stay where they were.
            includeDependenciesRecursively: false,
            groups: [
              {
                // #262: everything the first download needs travels in the first file itself. Left to the bundler (and
                // #233's GuideCore and StatusViews groups, which this replaces), it came as the first file plus thirteen
                // small ones, each its own request on a slow phone. Nothing loaded later is pulled in ('$initial' =
                // imported by the entry, directly or not).
                name: 'AppStart',
                tags: ['$initial'],
                priority: 10,
              },
              {
                // #233: what only the on-demand pages share (sign-in forms, a few icons) travels as one file.
                name: 'PageShared',
                test: (id: string) => /[\\/]src[\\/](components[\\/]auth[\\/]AccountUi|utils[\\/]authValidation)\.tsx?$/.test(id)
                  || /lucide-react[\\/]dist[\\/]esm[\\/]icons[\\/](eye|eye-off|image-plus|log-out|message-square-text)\.js$/.test(id),
              },
              {
                // #233: the guide's cost card loads when it nears the screen. What it alone took out of the first
                // download travels as one file (its estimate, pack button, texts and icons). Left to itself the
                // bundler cut these into eight small shared files, and their import lines in every page that
                // uses them put the stored shell over its budget. Nothing here is needed to start the app
                // (check-performance.mjs fails if the first download ever imports this file).
                name: 'PlanCostCard',
                test: (id: string) => /[\\/]src[\\/](components[\\/]planner[\\/](PlanCostCard|KeptEstimates|TripLinks|EstimateResult)|components[\\/]offline[\\/](PackDownloadButton|packText|ShellReadyNotice)|(api|utils)[\\/]planner)\.tsx?$/.test(id)
                  || /lucide-react[\\/]dist[\\/]esm[\\/]icons[\\/](calculator|hard-drive|users|cloud-download|flask-conical|map-pinned|pen-line|user)\.js$/.test(id),
              },
            ],
          },
        },
      },
    },
    server: {
      port: 5173,
      proxy: {
        '/api': {
          target: backendTarget,
          changeOrigin: true,
          secure: false,
        },
      },
    },
  };
});
