import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

const hub = 'http://127.0.0.1:29880'

export default defineConfig({
  plugins: [vue()],
  base: './',
  build: { outDir: '../web', emptyOutDir: true },
  server: { port: 29916, proxy: { '/api': hub, '/s/': hub } },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts'],
  },
})
