import { renameSync } from 'node:fs'
import { resolve } from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const SITE = resolve(import.meta.dirname, '../public')

/** Scripts, fonts and pictures go to /public, which the host's network serves by itself. The page goes to the server,
 *  which fills in the site's own address before sending it. */
const place = (): Plugin => {
  let out = ''
  return { name: 'place-page', apply: 'build', configResolved(c) { out = resolve(c.root, c.build.outDir) }, closeBundle() { if (out === SITE) renameSync(resolve(out, 'index.html'), resolve(SITE, '../api/page.html')) } }
}

// Dev server proxies the API (uvicorn api.app:app on :8000); the built app is served by FastAPI itself.
export default defineConfig({
  plugins: [react(), place()],
  build: { outDir: SITE, emptyOutDir: true },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
