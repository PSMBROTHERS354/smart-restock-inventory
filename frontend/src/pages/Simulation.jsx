import { useMemo, useState } from 'react'
import { ArrowDownRight, ArrowUpRight, RefreshCw, Play, Loader2, Radio } from 'lucide-react'
import { simulationApi, transactionsApi, productsApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { COLORS } from '../lib/status'
import { formatNumber, formatDateTime, timeAgo } from '../lib/format'

const TXN_META = {
  sale: { icon: ArrowDownRight, color: COLORS.coral, label: 'Sale' },
  receipt: { icon: ArrowUpRight, color: COLORS.teal, label: 'Receipt' },
  adjustment: { icon: RefreshCw, color: COLORS.amber, label: 'Adjustment' },
}

export default function Simulation() {
  const [ticking, setTicking] = useState(false)
  const [tickMessage, setTickMessage] = useState(null)

  const status = useApi(() => simulationApi.status(), [], { pollMs: 5000 })
  const transactions = useApi(() => transactionsApi.list({ limit: 50 }), [], { pollMs: 5000 })
  const products = useApi(() => productsApi.list({ limit: 500 }), [])

  const productMap = useMemo(() => {
    const map = new Map()
    for (const p of products.data || []) map.set(p.id, p)
    return map
  }, [products.data])

  async function handleTick() {
    setTicking(true)
    setTickMessage(null)
    try {
      await simulationApi.tick()
      setTickMessage('Tick executed — refreshing feed…')
      await Promise.all([status.reload(), transactions.reload()])
    } catch {
      setTickMessage("Couldn't trigger a tick. Is the backend running?")
    } finally {
      setTicking(false)
    }
  }

  const loading = status.loading || transactions.loading
  const error = status.error || transactions.error
  const recent = (transactions.data || []).slice(0, 8)
  const log = transactions.data || []

  return (
    <div>
      <PageHeader
        title="Simulation Status"
        description="Watch the background ticker generate sales, receipts, and restocks in real time."
        action={
          <button
            type="button"
            onClick={handleTick}
            disabled={ticking}
            className="flex items-center gap-2 bg-cobalt text-white text-sm font-medium px-4 py-2.5 rounded-xl shadow-sm shadow-cobalt/30 disabled:opacity-50 hover:brightness-110 transition-all"
          >
            {ticking ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
            Trigger Tick
          </button>
        }
      />

      {tickMessage && <p className="text-xs text-muted mb-4 -mt-3">{tickMessage}</p>}

      {error && <ErrorState onRetry={() => { status.reload(); transactions.reload() }} />}

      {!error && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
            <div className="bg-panel rounded-2xl border border-slate-200/80 shadow-sm p-5">
              <p className="text-xs font-medium text-muted uppercase tracking-wide mb-2">Ticker</p>
              <div className="flex items-center gap-2">
                <span
                  className="w-2.5 h-2.5 rounded-full"
                  style={{ backgroundColor: status.data?.enabled ? COLORS.teal : '#94A3B8' }}
                />
                <span className="font-display font-semibold text-ink">
                  {loading ? '—' : status.data?.enabled ? 'Running' : 'Stopped'}
                </span>
              </div>
            </div>
            <div className="bg-panel rounded-2xl border border-slate-200/80 shadow-sm p-5">
              <p className="text-xs font-medium text-muted uppercase tracking-wide mb-2">Interval</p>
              <p className="font-mono font-semibold text-2xl text-ink">
                {loading ? '—' : status.data?.interval_seconds}
                <span className="text-sm text-muted font-sans ml-1">sec</span>
              </p>
            </div>
            <div className="bg-panel rounded-2xl border border-slate-200/80 shadow-sm p-5">
              <p className="text-xs font-medium text-muted uppercase tracking-wide mb-2">Products</p>
              <p className="font-mono font-semibold text-2xl text-ink">
                {loading ? '—' : formatNumber(status.data?.product_count)}
              </p>
            </div>
            <div className="bg-panel rounded-2xl border border-slate-200/80 shadow-sm p-5">
              <p className="text-xs font-medium text-muted uppercase tracking-wide mb-2">Total Transactions</p>
              <p className="font-mono font-semibold text-2xl text-ink">
                {loading ? '—' : formatNumber(status.data?.transaction_count)}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <Panel
              title="Live Feed"
              className="xl:col-span-1"
              action={
                <span className="flex items-center gap-1.5 text-[11px] text-teal font-medium">
                  <Radio size={12} className="animate-pulse" />
                  live
                </span>
              }
            >
              {loading ? (
                <LoadingState />
              ) : recent.length === 0 ? (
                <EmptyState title="No activity yet" description="Trigger a tick to generate the first transaction." />
              ) : (
                <ul className="space-y-2">
                  {recent.map((t) => {
                    const meta = TXN_META[t.transaction_type] || TXN_META.adjustment
                    const Icon = meta.icon
                    const product = productMap.get(t.product_id)
                    return (
                      <li key={t.id} className="flex items-center gap-3">
                        <span
                          className="w-8 h-8 rounded-full flex items-center justify-center shrink-0"
                          style={{ backgroundColor: `${meta.color}1A`, color: meta.color }}
                        >
                          <Icon size={15} />
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="text-sm text-ink truncate">{product?.name || `Product #${t.product_id}`}</p>
                          <p className="text-[11px] text-muted">
                            {meta.label} · {t.quantity > 0 ? '+' : ''}
                            {t.quantity} · {timeAgo(t.created_at)}
                          </p>
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </Panel>

            <Panel title="Transaction Log" className="xl:col-span-2">
              {loading ? (
                <LoadingState />
              ) : log.length === 0 ? (
                <EmptyState title="No transactions yet" />
              ) : (
                <div className="overflow-x-auto max-h-[480px] overflow-y-auto">
                  <table className="w-full text-sm border-separate border-spacing-y-1">
                    <thead className="sticky top-0 bg-panel">
                      <tr>
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-2">Time</th>
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-2">Product</th>
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-2">Type</th>
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-2">Qty</th>
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-2">Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {log.map((t) => {
                        const meta = TXN_META[t.transaction_type] || TXN_META.adjustment
                        const product = productMap.get(t.product_id)
                        return (
                          <tr key={t.id} className="bg-slate-50/60">
                            <td className="px-2 py-2 rounded-l-xl text-[11px] text-muted whitespace-nowrap">
                              {formatDateTime(t.created_at)}
                            </td>
                            <td className="px-2 text-ink text-xs truncate max-w-[160px]">
                              {product?.name || `#${t.product_id}`}
                            </td>
                            <td className="px-2">
                              <span className="text-xs font-medium" style={{ color: meta.color }}>
                                {meta.label}
                              </span>
                            </td>
                            <td className="px-2 font-mono text-xs text-ink">
                              {t.quantity > 0 ? '+' : ''}
                              {t.quantity}
                            </td>
                            <td className="px-2 rounded-r-xl text-[11px] text-muted truncate max-w-[180px]">
                              {t.notes || '—'}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>
          </div>
        </>
      )}
    </div>
  )
}
