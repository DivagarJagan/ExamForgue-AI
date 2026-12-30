export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, ''),
  apiPrefix: '/api/v1',
  appStage: import.meta.env.VITE_APP_STAGE ?? 'Stage 1 — Foundation',
  enableSyntheticFallback: (import.meta.env.VITE_ENABLE_SYNTHETIC_FALLBACK ?? 'true') !== 'false',
} as const;

export function buildApiUrl(path: string): string {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${env.apiBaseUrl}${env.apiPrefix}${normalized}`;
}
