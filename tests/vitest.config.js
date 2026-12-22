import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('../src/frontend/src', import.meta.url)) },
    dedupe: ['vue', 'vue-router', 'pinia']
  },
  server: { fs: { allow: [fileURLToPath(new URL('../', import.meta.url))] } },
  test: {
    globals: true, environment: 'jsdom', setupFiles: ['frontend/setup.js'],
    environmentOptions: { jsdom: { pretendToBeVisual: true } },
    include: ['frontend/unit/*.spec.js']
  }
})
