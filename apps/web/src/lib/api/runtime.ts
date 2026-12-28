import { apiFetch } from './client'
import type { CreateClientConfig } from './gen/client.gen'

/**
 * Settings for the generated client (src/lib/api/gen). The generator was told
 * about this file (tools/api-client/openapi-ts.config.ts) and calls it once
 * when the client is created.
 */
export const createClientConfig: CreateClientConfig = (config) => ({
  ...config,
  fetch: apiFetch,
})
