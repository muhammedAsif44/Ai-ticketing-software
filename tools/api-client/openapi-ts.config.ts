import { defineConfig } from '@hey-api/openapi-ts'

// Builds the typed API client in apps/web/src/lib/api/gen from openapi.json.
// Run from the repo root: pnpm client (it exports openapi.json first).
//
// Why a separate package: the generator uses the TypeScript compiler API,
// which TypeScript 7 (the native Go version apps/web builds with) does not
// have. This package alone uses TypeScript 6.
export default defineConfig({
  input: './openapi.json',
  output: {
    path: '../../apps/web/src/lib/api/gen',
    // Fixed here, so a tsconfig.json in a parent folder cannot change the imports.
    importFileExtension: null,
  },
  plugins: [
    {
      name: '@hey-api/client-fetch',
      // Same origin: Vite proxies /api to FastAPI, so no base URL.
      baseUrl: false,
      throwOnError: true,
      // Adds the CSRF header and the silent refresh (see that file).
      runtimeConfigPath: '../../apps/web/src/lib/api/runtime.ts',
    },
    '@hey-api/typescript',
    '@hey-api/sdk',
    '@tanstack/react-query',
  ],
})
