import { useQuery } from '@tanstack/react-query'
import { fetchHealth } from './lib/api/health'

function App() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    retry: false,
  })

  let state: 'loading' | 'healthy' | 'unhealthy'
  let message: string
  if (health.isPending) {
    state = 'loading'
    message = 'Checking API...'
  } else if (health.isError) {
    state = 'unhealthy'
    message = `API not reachable: ${health.error.message}`
  } else {
    state = 'healthy'
    message = `API healthy, database ${health.data.database}`
  }

  return (
    <main className="page">
      <h1>Ticketing System</h1>
      <p className={`status status-${state}`} role="status" aria-live="polite">
        {message}
      </p>
      <button
        type="button"
        onClick={() => void health.refetch()}
        disabled={health.isFetching}
      >
        {health.isFetching ? 'Checking...' : 'Check again'}
      </button>
    </main>
  )
}

export default App
