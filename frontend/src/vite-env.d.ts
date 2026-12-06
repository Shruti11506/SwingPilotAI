/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string
  readonly VITE_API_TIMEOUT_MS?: string
  readonly VITE_HEALTH_POLL_MS?: string
  readonly VITE_MARKET_TIMEOUT_MS?: string
  readonly VITE_SCAN_TIMEOUT_MS?: string
  readonly VITE_BACKEND_PROXY?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
