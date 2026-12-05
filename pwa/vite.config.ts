import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

const BASE = '/app/'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // Same contract as frontend/: the browser always calls relative /api/*, and in
  // dev Vite forwards it to the backend with the prefix stripped (Caddy does the
  // same in production).
  const apiProxyTarget = env.VITE_API_PROXY_TARGET || 'http://localhost:8000'

  return {
    // Served under /app/ on the app's own host, next to the staff web app
    // (Caddy strips the prefix). Assets, the router, the manifest and the
    // service worker scope all follow this.
    base: BASE,
    plugins: [
      react(),
      tailwindcss(),
      VitePWA({
        registerType: 'prompt',
        injectRegister: false,
        includeAssets: ['icon.svg', 'apple-touch-icon-180x180.png', 'favicon.ico'],
        manifest: {
          name: 'MultiAI',
          short_name: 'MultiAI',
          description: 'Your Micro Club event photos, found for you.',
          lang: 'en',
          start_url: BASE,
          scope: BASE,
          id: BASE,
          display: 'standalone',
          orientation: 'portrait',
          background_color: '#00012C',
          theme_color: '#00012C',
          icons: [
            { src: 'pwa-64x64.png', sizes: '64x64', type: 'image/png' },
            { src: 'pwa-192x192.png', sizes: '192x192', type: 'image/png' },
            { src: 'pwa-512x512.png', sizes: '512x512', type: 'image/png' },
            {
              src: 'maskable-icon-512x512.png',
              sizes: '512x512',
              type: 'image/png',
              purpose: 'maskable',
            },
          ],
        },
        workbox: {
          // Only the app shell is cached. Member photos and API answers are
          // private: never let them land in a cache shared by the origin.
          globPatterns: ['**/*.{js,css,html,svg,png,ico,woff2}'],
          navigateFallback: `${BASE}index.html`,
          // Only the PWA's own pages: never answer for the staff app or the API.
          navigateFallbackAllowlist: [new RegExp(`^${BASE}`)],
          navigateFallbackDenylist: [/^\/api\//],
          runtimeCaching: [
            {
              urlPattern: ({ url }) => url.pathname.startsWith('/api/'),
              handler: 'NetworkOnly',
            },
          ],
        },
      }),
    ],
    server: {
      proxy: {
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ''),
        },
      },
    },
    test: {
      environment: 'jsdom',
      clearMocks: true,
    },
  }
})
