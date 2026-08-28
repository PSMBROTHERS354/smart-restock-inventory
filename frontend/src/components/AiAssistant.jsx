import { useEffect, useRef, useState } from 'react'
import { Sparkles, X, Send, Loader2, AlertTriangle } from 'lucide-react'
import { queryApi } from '../api/client'
import { formatNumber } from '../lib/format'

const SUGGESTIONS = [
  'Which items are critical this week?',
  'Show low stock in Electronics',
  'What needs reordering from Northwind Wholesale?',
  'Which items had an unusual sales spike?',
]

const VISIBLE_PRODUCT_COUNT = 6

function ResultCard({ result, expanded, onToggleExpanded }) {
  const products = result.products || []
  const visibleProducts = expanded ? products : products.slice(0, VISIBLE_PRODUCT_COUNT)
  const hiddenCount = products.length - VISIBLE_PRODUCT_COUNT

  return (
    <div className="space-y-3">
      <p className="text-sm text-ink leading-relaxed">{result.summary}</p>
      {result.warning && (
        <div className="flex items-start gap-2 text-xs text-amber bg-amber/10 rounded-lg px-2.5 py-2">
          <AlertTriangle size={14} className="shrink-0 mt-0.5" />
          <span>{result.warning}</span>
        </div>
      )}
      {products.length > 0 && (
        <ul className="space-y-1.5">
          {visibleProducts.map((p) => (
            <li
              key={p.product_id}
              className="flex items-center justify-between gap-2 text-xs bg-slate-50 rounded-lg px-2.5 py-2"
            >
              <div className="min-w-0">
                <p className="font-medium text-ink truncate">{p.name}</p>
                <p className="font-mono text-[10px] text-muted">{p.sku}</p>
              </div>
              <div className="text-right shrink-0">
                <p className="font-mono font-semibold text-ink">{formatNumber(p.current_stock)}</p>
                <p className="text-[10px] text-muted">
                  {p.days_until_stockout != null ? `${p.days_until_stockout.toFixed(1)}d left` : 'in stock'}
                </p>
              </div>
            </li>
          ))}
          {hiddenCount > 0 && (
            <li>
              <button
                type="button"
                onClick={onToggleExpanded}
                className="w-full text-center text-[11px] font-medium text-cobalt hover:underline pt-1"
              >
                {expanded ? 'Show less' : `+${hiddenCount} more`}
              </button>
            </li>
          )}
        </ul>
      )}
    </div>
  )
}

export function AiAssistant() {
  const [open, setOpen] = useState(false)
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const [lastQuestion, setLastQuestion] = useState('')
  const [expanded, setExpanded] = useState(false)
  const scrollRef = useRef(null)
  const inputRef = useRef(null)
  const panelRef = useRef(null)
  const toggleButtonRef = useRef(null)

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight
  }, [result, loading])

  // Closing (X, clicking outside, or the toggle button) always resets back
  // to the fresh empty state, so reopening shows suggestions again instead
  // of the previous question/answer.
  function resetConversation() {
    setQuestion('')
    setLoading(false)
    setError(null)
    setResult(null)
    setLastQuestion('')
    setExpanded(false)
  }

  function closePopover() {
    setOpen(false)
    resetConversation()
  }

  function toggleOpen() {
    setOpen((wasOpen) => {
      if (wasOpen) resetConversation()
      return !wasOpen
    })
  }

  useEffect(() => {
    if (!open) return undefined
    function handlePointerDown(e) {
      const clickedInsidePanel = panelRef.current?.contains(e.target)
      const clickedToggleButton = toggleButtonRef.current?.contains(e.target)
      if (!clickedInsidePanel && !clickedToggleButton) closePopover()
    }
    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])

  async function ask(text) {
    const trimmed = text.trim()
    if (!trimmed || loading) return
    setLoading(true)
    setError(null)
    setExpanded(false)
    setLastQuestion(trimmed)
    setQuestion('')
    try {
      const data = await queryApi.ask(trimmed)
      setResult(data)
    } catch {
      setError("Couldn't reach the assistant. Is the backend running?")
      setResult(null)
    } finally {
      setLoading(false)
    }
  }

  function handleSubmit(e) {
    e.preventDefault()
    ask(question)
  }

  function applySuggestion(suggestion) {
    setQuestion(suggestion)
    inputRef.current?.focus()
  }

  return (
    <>
      {open && (
        <div
          ref={panelRef}
          className="fixed bottom-24 right-6 z-50 w-[360px] max-h-[70vh] flex flex-col bg-panel rounded-2xl shadow-xl border border-slate-200 overflow-hidden"
        >
          <header className="flex items-center justify-between px-4 py-3 bg-cobalt text-white">
            <div className="flex items-center gap-2">
              <Sparkles size={16} />
              <p className="font-display font-semibold text-sm">Ask your inventory</p>
            </div>
            <button
              type="button"
              onClick={closePopover}
              className="text-white/80 hover:text-white"
              aria-label="Close assistant"
            >
              <X size={18} />
            </button>
          </header>

          <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-4 space-y-4">
            {!result && !loading && !error && (
              <div className="space-y-3">
                <p className="text-sm text-muted">
                  Ask a plain-language question about your inventory — I'll turn it into a filtered
                  view and a summary.
                </p>
                <div className="flex flex-col gap-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => applySuggestion(s)}
                      className="text-left text-xs font-medium text-cobalt bg-cobalt/10 hover:bg-cobalt/15 rounded-lg px-3 py-2 transition-colors"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {lastQuestion && (loading || result || error) && (
              <p className="text-xs font-medium text-muted italic">"{lastQuestion}"</p>
            )}

            {loading && (
              <div className="flex items-center gap-2 text-sm text-muted">
                <Loader2 size={16} className="animate-spin" />
                Thinking…
              </div>
            )}

            {error && (
              <div className="flex items-start gap-2 text-sm text-coral bg-coral/10 rounded-lg px-3 py-2">
                <AlertTriangle size={15} className="shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {!loading && result && (
              <ResultCard result={result} expanded={expanded} onToggleExpanded={() => setExpanded((v) => !v)} />
            )}
          </div>

          <form onSubmit={handleSubmit} className="border-t border-slate-100 p-3 flex gap-2">
            <input
              ref={inputRef}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about your inventory…"
              className="flex-1 text-sm bg-slate-100 rounded-lg px-3 py-2 outline-none focus:ring-2 focus:ring-cobalt/40"
            />
            <button
              type="submit"
              disabled={loading || !question.trim()}
              className="shrink-0 w-9 h-9 rounded-lg bg-cobalt text-white flex items-center justify-center disabled:opacity-40 transition-opacity"
              aria-label="Send question"
            >
              <Send size={16} />
            </button>
          </form>
        </div>
      )}

      <button
        ref={toggleButtonRef}
        type="button"
        onClick={toggleOpen}
        className="fixed bottom-6 right-6 z-50 w-14 h-14 rounded-full bg-cobalt text-white shadow-lg shadow-cobalt/40 flex items-center justify-center hover:brightness-110 active:scale-95 transition-all"
        aria-label="Toggle AI assistant"
      >
        {open ? <X size={22} /> : <Sparkles size={22} />}
      </button>
    </>
  )
}
