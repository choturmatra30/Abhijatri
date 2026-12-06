import { readFileSync, existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const read = (rel: string) => readFileSync(resolve(ROOT, rel), 'utf8');

describe('Self-hosted fonts and CSP', () => {
  it('removes Google Fonts and inline scripts/styles from index.html', () => {
    const html = read('index.html');
    expect(html).not.toMatch(/fonts\.googleapis\.com|fonts\.gstatic\.com/i);
    expect(html).not.toMatch(/<style[\s>]/i);
    const scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
    expect(scripts.length).toBeGreaterThanOrEqual(2);
    for (const [, attrs, body] of scripts) {
      expect(attrs).toMatch(/\bsrc=["'][^"']+["']/i);
      expect(body.trim()).toBe('');
    }
    expect(html).toContain('src="/boot.js"');
    expect(html).toContain('href="/boot.css"');
    expect(existsSync(resolve(ROOT, 'public/boot.js'))).toBe(true);
    expect(existsSync(resolve(ROOT, 'public/boot.css'))).toBe(true);
  });

  it('ships valid WOFF2 font files and license in public/fonts', () => {
    const fonts = [
      'public/fonts/hind-siliguri-bengali-400.woff2',
      'public/fonts/hind-siliguri-bengali-700.woff2',
      'public/fonts/inter-latin-variable.woff2',
    ];
    for (const file of fonts) {
      const buf = readFileSync(resolve(ROOT, file));
      expect(buf.subarray(0, 4).toString('ascii')).toBe('wOF2');
    }
    expect(existsSync(resolve(ROOT, 'public/fonts/OFL.txt'))).toBe(true);
  });

  it('caches same-origin /fonts/ instead of Google Fonts in sw.ts', () => {
    const sw = read('src/sw.ts');
    expect(sw).not.toMatch(/fonts\.googleapis\.com|fonts\.gstatic\.com/i);
    expect(sw).toContain("url.pathname.startsWith('/fonts/')");
  });

  it('defines a strict Content-Security-Policy and font cache rule in vercel.json', () => {
    const config = JSON.parse(read('vercel.json')) as {
      headers: { source: string; headers: { key: string; value: string }[] }[];
    };
    const fontRule = config.headers.find((r) => r.source === '/fonts/(.*)');
    expect(fontRule?.headers.find((h) => h.key === 'Cache-Control')?.value).toContain('immutable');

    const rootRule = config.headers.find((r) => r.source === '/(.*)');
    const csp = rootRule?.headers.find((h) => h.key === 'Content-Security-Policy')?.value ?? '';
    expect(csp).not.toMatch(/fonts\.googleapis\.com|fonts\.gstatic\.com/i);
    expect(csp).toContain("default-src 'none'");
    expect(csp).toContain("font-src 'self'");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("worker-src 'self'");
    expect(csp).toContain("manifest-src 'self'");
    expect(csp).toContain("style-src-elem 'self'");
    expect(csp).toContain('https://challenges.cloudflare.com');
    expect(csp).toContain('https://tile.openstreetmap.org');
    expect(csp).toContain('https://*.supabase.co');

    const directives = Object.fromEntries(
      csp.split(';').map((part) => {
        const [name, ...rest] = part.trim().split(/\s+/);
        return [name, rest.join(' ')];
      }),
    );
    expect(directives['script-src']).toBe("'self' https://challenges.cloudflare.com");
    expect(directives['script-src']).not.toContain('unsafe-inline');
    expect(directives['script-src']).not.toContain('unsafe-eval');
    expect(directives['style-src-elem']).toBe("'self'");
  });
});
