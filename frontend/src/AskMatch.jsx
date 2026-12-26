// "Ask the match": a fan types a question, the server answers from stored ball data only.
// The LLM on the server only picks which stat to compute; Python fills in the numbers.
// Questions the data can't answer come back with refused=true and a polite message.
import { useState } from 'react'
import { api } from './api'

const MAX_LEN = 300
const EXAMPLES = ['What is the score?', 'Who is the top scorer?', 'How many runs needed?', 'How many sixes?']

function errorText(err) {
  if (err.status === 429) return 'Too many questions: max 10 a minute. Try again shortly.'
  if (err.status === 401) return 'Please log in again to ask.'
  return err.message || 'Could not get an answer.'
}

export default function AskMatch({ matchId, user }) {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState(null) // {question, answer, refused}
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function ask(q) {
    const text = q.trim()
    if (!text || busy) return
    setBusy(true)
    setError('')
    try {
      const d = await api(`/api/matches/${matchId}/ask`, { method: 'POST', body: { question: text } })
      setResult({ question: text, answer: d.answer, refused: !!d.refused })
      setQuestion('')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  function onSubmit(e) {
    e.preventDefault()
    ask(question)
  }

  return (
    <section className="card" aria-labelledby="ask-title">
      <h2 id="ask-title">Ask the match</h2>
      {!user ? (
        <p className="muted small">
          <a href="#/login">Log in</a> to ask questions about this match.
        </p>
      ) : (
        <>
          <form className="ask-form" onSubmit={onSubmit}>
            <label htmlFor="ask-input" className="sr-only">
              Your question
            </label>
            <input
              id="ask-input"
              value={question}
              maxLength={MAX_LEN}
              placeholder="e.g. Who has the most wickets?"
              onChange={(e) => setQuestion(e.target.value)}
            />
            <button type="submit" disabled={busy || !question.trim()}>
              {busy ? 'Thinking…' : 'Ask'}
            </button>
          </form>
          <div className="ask-examples">
            {EXAMPLES.map((q) => (
              <button key={q} type="button" className="link" disabled={busy} onClick={() => ask(q)}>
                {q}
              </button>
            ))}
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {result && (
            <div className={result.refused ? 'answer refused' : 'answer'} aria-live="polite">
              <p className="muted small">Q: {result.question}</p>
              <p>{result.answer}</p>
            </div>
          )}
        </>
      )}
    </section>
  )
}
