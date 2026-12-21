import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // The repo keeps a single .env at its root (see .env.example).
  envDir: '../..',
})
