import { lazy, Suspense, useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { ask, getHealth, type Health } from './api'
import type { Heat } from './Orb'

// The 3D scene is its own chunk, so the chat is usable before three.js has loaded.
const Orb = lazy(() => import('./Orb'))

type Message = { id: number; role: 'user' | 'bot'; text: string; sources?: string[] }

const SUGGESTIONS = [
  "What are Sridhar's skills?",
  'How many years of experience?',
  'Which projects has he worked on?',
]

const START_COMMAND = String.raw`..\..\..\.venv\Scripts\python.exe -m uvicorn api:app --port 8000`

type Backend =
  | { kind: 'offline' }
  | { kind: 'loading' }
  | { kind: 'failed'; message: string }
  | { kind: 'ready'; health: Health }

function useBackend(): [Backend, () => void] {
  const [backend, setBackend] = useState<Backend>({ kind: 'loading' })
  const [tick, setTick] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let timer: number | undefined

    const poll = async () => {
      try {
        const health = await getHealth(controller.signal)
        if (health.status === 'ready') {
          setBackend({ kind: 'ready', health })
          return
        }
        setBackend(
          health.status === 'error'
            ? { kind: 'failed', message: health.error ?? 'Unknown error.' }
            : { kind: 'loading' },
        )
      } catch {
        if (controller.signal.aborted) return
        setBackend({ kind: 'offline' })
      }
      timer = window.setTimeout(poll, 2000)
    }

    poll()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [tick])

  return [backend, () => setTick((n) => n + 1)]
}

function Skeleton({ label }: { label: string }) {
  return (
    <div className="skeleton" role="img" aria-label={label}>
      <span />
      <span />
      <span />
    </div>
  )
}

export default function App() {
  const [backend, recheck] = useBackend()
  const [messages, setMessages] = useState<Message[]>([])
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState<{ question: string; message: string } | null>(null)
  const [draft, setDraft] = useState('')
  const nextId = useRef(1)
  const log = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)

  const ready = backend.kind === 'ready'

  useEffect(() => {
    const el = log.current
    if (el) el.scrollTop = el.scrollHeight
  }, [messages, pending, failure])

  const send = useCallback(async (question: string, echo = true) => {
    setFailure(null)
    setPending(true)
    if (echo) setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: question }])
    try {
      const { answer, sources } = await ask(question)
      setMessages((m) => [...m, { id: nextId.current++, role: 'bot', text: answer, sources }])
    } catch (err) {
      setFailure({ question, message: err instanceof Error ? err.message : 'Something went wrong.' })
    } finally {
      setPending(false)
      input.current?.focus()
    }
  }, [])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const question = draft.trim()
    if (!question || pending || !ready) return
    setDraft('')
    void send(question)
  }

  const heat: Heat = pending ? 'hot' : ready ? 'warm' : 'cold'

  let status: string
  if (pending) status = 'Searching the documents and writing an answer.'
  else if (backend.kind === 'ready') {
    const { provider, model } = backend.health
    status =
      provider === 'ollama'
        ? `${model} is ready, running locally through Ollama.`
        : `${model} is ready, running on Groq.`
  } else if (backend.kind === 'offline') status = 'The API is not running.'
  else if (backend.kind === 'failed') status = 'The documents could not be loaded.'
  else status = 'Reading the documents.'

  return (
    <div className="app">
      <header className="bar">
        <h1 className="wordmark">Resume chat</h1>
        {backend.kind === 'ready' && (
          <p className="bar-note">
            {backend.health.documents} {backend.health.documents === 1 ? 'document' : 'documents'} indexed
          </p>
        )}
      </header>

      <main className="workspace">
        <section className="stage" aria-label="Assistant status">
          <Suspense fallback={null}>
            <Orb heat={heat} />
          </Suspense>
          <p className="status" role="status">
            {status}
          </p>
        </section>

        <section className="chat" aria-label="Conversation">
          <div className="log" ref={log}>
            {backend.kind === 'offline' && (
              <div className="notice">
                <h2>The API is not running.</h2>
                <p>Start it from the DataIngest folder, then check again.</p>
                <code className="command">{START_COMMAND}</code>
                <button type="button" className="btn btn--primary" onClick={recheck}>
                  Check again
                </button>
              </div>
            )}

            {backend.kind === 'loading' && (
              <div className="notice">
                <h2>Building the index.</h2>
                <p>Reading your documents and loading the embedding model. The first start takes a moment.</p>
                <Skeleton label="Loading" />
              </div>
            )}

            {backend.kind === 'failed' && (
              <div className="notice" role="alert">
                <h2>The documents could not be loaded.</h2>
                <p>{backend.message}</p>
                <button type="button" className="btn btn--primary" onClick={recheck}>
                  Check again
                </button>
              </div>
            )}

            {ready && messages.length === 0 && !pending && !failure && (
              <div className="notice">
                <h2>Ask about the resume.</h2>
                <p>Answers come from the Word documents in your ExtDoc folder. Start with one of these.</p>
                <ul className="chips">
                  {SUGGESTIONS.map((s) => (
                    <li key={s}>
                      <button type="button" className="btn btn--ghost" onClick={() => void send(s)}>
                        {s}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {messages.map((m) => (
              <article key={m.id} className={`msg msg--${m.role}`}>
                <p>{m.text}</p>
                {m.sources && m.sources.length > 0 && <p className="from">From {m.sources.join(', ')}</p>}
              </article>
            ))}

            {pending && (
              <article className="msg msg--bot reply-loading">
                <span className="visually-hidden">Writing an answer</span>
                <span className="reply-dots" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </span>
              </article>
            )}

            {failure && (
              <article className="msg msg--error" role="alert">
                <p>The assistant could not answer.</p>
                <p className="detail">{failure.message}</p>
                <button
                  type="button"
                  className="btn btn--ghost"
                  onClick={() => void send(failure.question, false)}
                >
                  Try again
                </button>
              </article>
            )}
          </div>

          <form className="composer" onSubmit={submit}>
            <label className="visually-hidden" htmlFor="question">
              Your question
            </label>
            <input
              id="question"
              ref={input}
              className="field"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={ready ? 'Ask a question about the documents' : 'Waiting for the API'}
              disabled={!ready}
              autoComplete="off"
              maxLength={2000}
            />
            <button type="submit" className="btn btn--primary" disabled={!ready || pending || !draft.trim()}>
              Send
            </button>
          </form>
        </section>
      </main>
    </div>
  )
}
