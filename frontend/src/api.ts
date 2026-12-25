export type Health = {
  status: 'loading' | 'ready' | 'error'
  error: string | null
  provider: 'ollama' | 'groq'
  model: string
  documents: number
}

export type Answer = { answer: string; sources: string[] }

async function readError(res: Response): Promise<string> {
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') return body.detail
  } catch {
    // body was not JSON
  }
  return `The server answered with status ${res.status}.`
}

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const res = await fetch('/api/health', { signal })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}

export async function ask(question: string, signal?: AbortSignal): Promise<Answer> {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
    signal,
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json()
}
