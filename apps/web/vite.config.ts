import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.ts', 'src/**/*.test.tsx'],
    restoreMocks: true,
  },
  build: {
    rollupOptions: {
      output: {
        onlyExplicitManualChunks: true,
        manualChunks(id) {
          if (id.includes('/node_modules/@react-three/fiber/')) return 'react-three-fiber'
          if (id.includes('/node_modules/@react-three/drei/')) return 'react-three-drei'

          if (id.endsWith('/node_modules/three/src/Three.js')) return undefined
          if (
            id.includes('/node_modules/three/src/renderers/') ||
            id.endsWith('/node_modules/three/src/materials/ShaderMaterial.js') ||
            id.endsWith('/node_modules/three/src/materials/RawShaderMaterial.js') ||
            id.endsWith('/node_modules/three/src/materials/Materials.js') ||
            id.endsWith('/node_modules/three/src/extras/PMREMGenerator.js') ||
            id.endsWith('/node_modules/three/src/loaders/MaterialLoader.js') ||
            id.endsWith('/node_modules/three/src/loaders/ObjectLoader.js')
          ) {
            return 'three-renderers'
          }
          if (id.includes('/node_modules/three/src/')) return 'three-core'
        },
      },
    },
  },
  resolve: {
    alias: {
      three: '../../node_modules/three/src/Three.js',
    },
  },
  server: {
    host: '0.0.0.0',
    port: 5173,
    allowedHosts: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
