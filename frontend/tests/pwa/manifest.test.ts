/**
 * PWA manifest test — verifies the generated ``dist/manifest.webmanifest``
 * has the fields required by an installable PWA and that they match
 * the values we declared in ``vite.config.ts``.
 *
 * This runs against the BUILD OUTPUT, and an absent build fails it rather
 * than skipping it. The previous shape was ``describe.skipIf(!hasBuild)``
 * over ``readFileSync(MANIFEST) : '{}'``, which meant an unbuilt tree
 * parsed an empty object, asserted nothing, and reported green - a result
 * indistinguishable from a manifest that carries every field. ``dist/`` is
 * gitignored and nothing in this suite builds it, so that was the ordinary
 * state of this file, not a corner case.
 *
 * See service-worker.test.ts for who pays the build these tests need.
 */
import { describe, it, expect } from 'vitest';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { BRAND } from '../../src/config/brand';

const DIST = resolve(__dirname, '..', '..', 'dist');
const MANIFEST = resolve(DIST, 'manifest.webmanifest');

let cached: Record<string, unknown> | null = null;

function manifestJson(): Record<string, unknown> {
  if (cached === null) {
    if (!existsSync(MANIFEST)) {
      throw new Error(
        `No build output to inspect: ${MANIFEST} does not exist.\n` +
          'These tests read the build output, so run `npm run build` in frontend/ ' +
          'before them. This is a failure rather than a skip on purpose: a ' +
          'build-output test that skips itself reports green without having read ' +
          'anything, and nobody can tell that apart from a clean result.',
      );
    }
    cached = JSON.parse(readFileSync(MANIFEST, 'utf-8')) as Record<string, unknown>;
  }
  return cached;
}

describe('PWA manifest', () => {
  // White-label: name, short name and theme colour come from src/config/brand.ts.
  it('has the required identity fields', () => {
    const manifest = manifestJson();
    expect(manifest.name).toBe(BRAND.name);
    expect(manifest.short_name).toBe(BRAND.shortName);
    expect(typeof manifest.description).toBe('string');
  });

  it('sets the brand theme colour', () => {
    const manifest = manifestJson();
    expect(manifest.theme_color).toBe(BRAND.primaryColor);
    expect(typeof manifest.background_color).toBe('string');
  });

  it('declares display=standalone and a scope that resolves to the app root', () => {
    const manifest = manifestJson();
    expect(manifest.display).toBe('standalone');
    // Relative on purpose so the same manifest works under /demo; resolved against its own URL.
    expect(manifest.start_url).toBe('./');
    expect(manifest.scope).toBe('./');
    for (const base of ['https://example.test/manifest.webmanifest', 'https://example.test/demo/manifest.webmanifest']) {
      const root = new URL('.', base).href;
      expect(new URL(manifest.start_url as string, base).href).toBe(root);
      expect(new URL(manifest.scope as string, base).href).toBe(root);
    }
  });

  it('ships the brand icon, also as a maskable variant', () => {
    const icons = manifestJson().icons as Array<{ src: string; sizes: string; purpose?: string }>;
    expect(Array.isArray(icons)).toBe(true);
    expect(icons.length).toBeGreaterThan(0);

    const maskable = icons.find((i) => (i.purpose ?? '').includes('maskable'));
    expect(maskable, 'manifest must include a maskable icon for adaptive launchers').toBeTruthy();

    // Every icon is a file under public/ (the brand icon or the generated monogram).
    for (const icon of icons) {
      expect(existsSync(resolve(__dirname, '..', '..', 'public', icon.src.replace(/^\/+/, ''))), icon.src).toBe(true);
    }
  });
});

// Always-on assertion: this one reads the source config, so it answers
// before a build too. It is what catches somebody dropping the PWA plugin
// from vite.config.ts, which the build-output half above would report as a
// missing file rather than as a removed plugin.
describe('PWA plugin configuration', () => {
  it('vite.config.ts still wires VitePWA with the brand manifest', () => {
    const config = readFileSync(resolve(__dirname, '..', '..', 'vite.config.ts'), 'utf-8');
    expect(config).toContain('VitePWA');
    expect(config).toContain('name: BRAND.name');
    expect(config).toContain('short_name: BRAND.shortName');
    expect(config).toContain('theme_color: BRAND.primaryColor');
  });
});
