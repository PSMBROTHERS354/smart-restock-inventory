import { TrendingUp, TrendingDown } from 'lucide-react'
import { productsApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { PageHeader } from '../components/PageHeader'
import { CategoryBadge } from '../components/CategoryBadge'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { getAnomalyTypeMeta } from '../lib/status'
import { formatNumber } from '../lib/format'

function AnomalyEntryRow({ entry }) {
  const { color, label } = getAnomalyTypeMeta(entry.anomaly_type)
  const Icon = entry.anomaly_type === 'spike' ? TrendingUp : TrendingDown
  const expectedLow = Math.max(0, entry.expected_mean - entry.std_dev)
  const expectedHigh = entry.expected_mean + entry.std_dev

  return (
    <div className="rounded-xl border-l-4 bg-slate-50/60 px-3 py-3" style={{ borderLeftColor: color }}>
      <div className="flex items-center justify-between gap-2 mb-2">
        <span
          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
          style={{ backgroundColor: `${color}1A`, color }}
        >
          <Icon size={12} />
          {label}
        </span>
        <span className="text-[11px] text-muted">{entry.day}</span>
      </div>

      <div className="grid grid-cols-3 gap-2 mb-2">
        <div>
          <p className="text-[10px] text-muted uppercase tracking-wide">Quantity</p>
          <p className="font-mono font-semibold text-ink">{formatNumber(entry.quantity)}</p>
        </div>
        <div>
          <p className="text-[10px] text-muted uppercase tracking-wide">Expected</p>
          <p className="font-mono text-xs text-ink">
            {expectedLow.toFixed(1)}–{expectedHigh.toFixed(1)}
          </p>
        </div>
        <div>
          <p className="text-[10px] text-muted uppercase tracking-wide">Z-score</p>
          <p className="font-mono text-xs text-ink">{entry.z_score != null ? entry.z_score.toFixed(2) : '—'}</p>
        </div>
      </div>

      {entry.explanation && <p className="text-xs text-ink leading-relaxed">{entry.explanation}</p>}
    </div>
  )
}

export default function Anomalies() {
  const { data, loading, error, reload } = useApi(() => productsApi.allAnomalies(), [])
  const items = data?.items || []

  return (
    <div>
      <PageHeader
        title="Anomalies"
        description="Days where sales volume broke sharply from a product's own recent pattern."
      />

      {loading && <LoadingState />}
      {error && <ErrorState onRetry={reload} />}
      {!loading && !error && items.length === 0 && (
        <EmptyState
          icon={TrendingUp}
          title="No anomalies detected"
          description="Every product's recent sales pattern looks normal."
        />
      )}

      {!loading && !error && items.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {items.map((item) => (
            <div key={item.product_id} className="bg-panel rounded-2xl border border-slate-200/80 shadow-sm p-4">
              <div className="flex items-center gap-2.5 mb-3">
                <CategoryBadge category={item.category} size={32} />
                <div className="min-w-0">
                  <p className="font-medium text-sm text-ink truncate">{item.name}</p>
                  <p className="font-mono text-[11px] text-muted">{item.sku}</p>
                </div>
              </div>
              <div className="space-y-2">
                {item.anomalies.map((entry, i) => (
                  <AnomalyEntryRow key={`${item.product_id}-${entry.day}-${i}`} entry={entry} />
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
