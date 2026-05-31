import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

const statGenerators = [
  {
    dataPath: path.resolve(__dirname, '../backend/data/cleaned/nba_games_clean.csv'),
    scriptPath: path.resolve(__dirname, 'scripts/generate-nba-team-stats.mjs'),
  },
  {
    dataPath: path.resolve(__dirname, '../backend/data/cleaned/college_football_games_clean.csv'),
    scriptPath: path.resolve(__dirname, 'scripts/generate-college-football-team-stats.mjs'),
  },
]

// Function: generatedStatsWatcher
const generatedStatsWatcher = () => ({
  name: 'generated-stats-watcher',
  configureServer(server) {
    server.watcher.add(statGenerators.map(({ dataPath }) => dataPath))
    server.watcher.on('change', changedPath => {
      const generator = statGenerators.find(({ dataPath }) => path.resolve(changedPath) === dataPath)
      if (!generator) return

      execFileSync(process.execPath, [generator.scriptPath], {
        cwd: __dirname,
        stdio: 'inherit',
      })
      server.ws.send({ type: 'full-reload' })
    })
  },
})

export default defineConfig({
  plugins: [react(), generatedStatsWatcher()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      }
    }
  }
})
