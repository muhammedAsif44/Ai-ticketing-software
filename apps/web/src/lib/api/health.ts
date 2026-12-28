export type HealthResponse = {
  status: 'ok' | 'error'
  database: 'ok' | 'error'
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health')
  if (!response.ok) {
    throw new Error(`API answered ${response.status}`)
  }
  return (await response.json()) as HealthResponse
}
