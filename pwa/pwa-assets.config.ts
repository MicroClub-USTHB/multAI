import { defineConfig, minimal2023Preset } from '@vite-pwa/assets-generator/config'

// `npm run icons` regenerates the PNG icons in public/ from public/icon.svg
// (the same logo as the mobile app). The generated files are committed.
export default defineConfig({
  headLinkOptions: { preset: '2023' },
  preset: {
    ...minimal2023Preset,
    maskable: { ...minimal2023Preset.maskable, padding: 0.3, resizeOptions: { background: '#6E56F8' } },
    apple: { ...minimal2023Preset.apple, padding: 0.3, resizeOptions: { background: '#6E56F8' } },
  },
  images: ['public/icon.svg'],
})
