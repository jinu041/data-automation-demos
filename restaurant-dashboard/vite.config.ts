import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// base './' lets the built folder run from any address, not only from the root of a domain
export default defineConfig({ base: './', plugins: [react()] })
