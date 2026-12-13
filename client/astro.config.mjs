import { defineConfig } from 'astro/config';
import react from '@astrojs/react';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

function precacheSwAssets() {
  return {
    name: 'precache-sw-assets',
    hooks: {
      'astro:build:done': ({ dir }) => {
        const distDir = fileURLToPath(dir);
        const astroDir = path.join(distDir, '_astro');
        const swPath = path.join(distDir, 'sw.js');
        if (!fs.existsSync(swPath) || !fs.existsSync(astroDir)) return;

        const assetUrls = fs
          .readdirSync(astroDir)
          .filter((name) => /\.(js|css|woff2?|ttf|svg|png)$/i.test(name))
          .map((name) => `/_astro/${name}`);

        const swSource = fs.readFileSync(swPath, 'utf8');
        const updated = swSource.replace(
          '/*__PRECACHE_ASTRO__*/[]',
          JSON.stringify(assetUrls)
        );
        fs.writeFileSync(swPath, updated, 'utf8');
      },
    },
  };
}

// https://astro.build/config
export default defineConfig({
  integrations: [react(), precacheSwAssets()],
  devToolbar: {
    enabled: false,
  },
  vite: {
    ssr: {
      noExternal: ['gsap'],
    },
  },
});
