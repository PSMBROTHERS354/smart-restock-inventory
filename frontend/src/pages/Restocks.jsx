import { restocksApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { COLORS } from '../lib/status'
import { formatNumber, formatDateTime, formatCountdown } from '../lib/format'
import { PackageSearch } from 'lucide-react'

function msRemaining(expectedArrivalAt) {
  return new Date(expectedArrivalAt).getTime() - Date.now()
}

export default function Restocks() {
  // Restocks now arrive on a compressed simulated timescale (minutes, not
  // literal lead-time days), so poll frequently enough for the countdown and
  // progress bar to feel live.
  const { data, loading, error, reload } = useApi(() => restocksApi.list({ status: 'pending' }), [], {
    pollMs: 5000,
  })

  return (
    <div>
      <PageHeader title="Pending Restocks" description="Orders placed automatically once stock dropped below threshold." />

      {loading && <LoadingState />}
      {error && <ErrorState onRetry={reload} />}
      {!loading && !error && data?.length === 0 && (
        <EmptyState
          icon={PackageSearch}
          title="No restocks in flight"
          description="Every product is above its reorder threshold right now."
        />
      )}

      {!loading && !error && data?.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {data.map((r) => {
            const remaining = msRemaining(r.expected_arrival_at)
            return (
              <Panel key={r.id}>
                <div className="flex items-start justify-between gap-3 mb-3">
                  <div>
                    <p className="font-medium text-sm text-ink">{r.product_name}</p>
                    <p className="font-mono text-[11px] text-muted">{r.sku}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="font-mono font-semibold text-lg text-ink">+{formatNumber(r.quantity)}</p>
                    <p className="text-[11px] text-muted">units ordered</p>
                  </div>
                </div>

                <div className="mb-2">
                  <div className="w-full h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{ width: `${r.progress_pct}%`, backgroundColor: COLORS.teal }}
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between text-xs text-muted">
                  <span>{r.progress_pct.toFixed(0)}% of lead time elapsed</span>
                  <span className="font-medium text-ink">
                    {remaining <= 0 ? 'Arriving now' : `${formatCountdown(remaining)} remaining`}
                  </span>
                </div>

                <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-100 text-[11px] text-muted">
                  <span>{r.lead_time_days.toFixed(1)}-day lead time (simulated)</span>
                  <span>Expected {formatDateTime(r.expected_arrival_at)}</span>
                </div>
              </Panel>
            )
          })}
        </div>
      )}
    </div>
  )
}
