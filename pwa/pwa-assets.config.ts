import { defineConfig, minimal2023Preset } from '@vite-pwa/assets-generator/config'

// `npm run icons` regenerates the PNG icons in public/ from public/icon.svg
// (the MultiAI mascot of the web app, frontend/src/components/Mascot.tsx). The generated files are committed.
export default defineConfig({
  headLinkOptions: { preset: '2023' },
  preset: {
    ...minimal2023Preset,
    transparent: { ...minimal2023Preset.transparent, padding: 0.1 },
    maskable: { ...minimal2023Preset.maskable, padding: 0.3, resizeOptions: { background: '#00012C' } },
    apple: { ...minimal2023Preset.apple, padding: 0.3, resizeOptions: { background: '#00012C' } },
  },
  images: ['public/icon.svg'],
})
