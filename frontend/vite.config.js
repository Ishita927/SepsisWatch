// import { defineConfig } from 'vite'
// import react from '@vitejs/plugin-react'
// import tailwindcss from '@tailwindcss/vite'

// export default defineConfig({
//   plugins: [react(), tailwindcss()],
//   server: {
//     port: 5173,
//     proxy: { '/api': 'http://localhost:8000' },
//   },
// })

// import { defineConfig } from "vite";
// import react from "@vitejs/plugin-react";
// import tailwindcss from "@tailwindcss/vite";

// export default defineConfig({
//   plugins: [react(), tailwindcss()],
//   resolve: {
//     dedupe: ["react", "react-dom"],
//   },
//   optimizeDeps: {
//     include: [
//       "react",
//       "react-dom",
//       "react-router-dom",
//       "axios",
//       "recharts",
//       "lucide-react",
//     ],
//   },
//   server: { port: 5173 },
// });

import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    dedupe: ['react', 'react-dom'],   // <- the fix for "Invalid hook call"
  },
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
})