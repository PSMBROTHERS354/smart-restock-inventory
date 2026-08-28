import { PackagePlus } from 'lucide-react'
import { productsApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { PageHeader } from '../components/PageHeader'
import { CategoryBadge } from '../components/CategoryBadge'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { COLORS } from '../lib/status'
import { formatNumber, formatDays } from '../lib/format'

export default function Recommendations() {
  const { data, loading, error, reload } = useApi(
    () => productsApi.reorderRecommendations({ only_needed: true }),
    [],
  )
  const items = data?.items || []

  return (
    <div>
      <PageHeader
        title="Recommendations"
        description="What to order right now, how much, and why — sorted by urgency."
      />

      {loading && <LoadingState />}
      {error && <ErrorState onRetry={reload} />}
      {!loading && !error && items.length === 0 && (
        <EmptyState
          icon={PackagePlus}
          title="Nothing needs reordering"
          description="Every product is comfortably above its reorder point."
        />
      )}

      {!loading && !error && items.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {items.map((item) => (
            <div
              key={item.product_id}
              className="bg-panel rounded-2xl border-l-4 shadow-sm p-4"
              style={{ borderLeftColor: COLORS.amber }}
            >
              <div className="flex items-start justify-between gap-2 mb-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <CategoryBadge category={item.category} size={32} />
                  <div className="min-w-0">
                    <p className="font-medium text-sm text-ink truncate">{item.name}</p>
                    <p className="font-mono text-[11px] text-muted">{item.sku}</p>
                  </div>
                </div>
                {item.days_until_stockout != null && (
                  <span className="shrink-0 text-[11px] font-semibold text-coral bg-coral/10 px-2 py-1 rounded-full">
                    {formatDays(item.days_until_stockout)} left
                  </span>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3 mb-3">
                <div>
                  <p className="text-[10px] text-muted uppercase tracking-wide">Current Stock</p>
                  <p className="font-mono font-semibold text-lg text-ink">{formatNumber(item.current_stock)}</p>
                </div>
                <div>
                  <p className="text-[10px] text-muted uppercase tracking-wide">Recommended Order</p>
                  <p className="font-mono font-semibold text-lg text-cobalt">
                    +{formatNumber(item.suggested_reorder_qty)}
                  </p>
                </div>
              </div>

              <p className="text-xs text-muted leading-relaxed mb-3">{item.reasoning}</p>

              <div className="flex items-center justify-between pt-3 border-t border-slate-100 text-[11px] text-muted">
                <span className="truncate">{item.supplier_name || 'Unknown supplier'}</span>
                <span className="font-mono shrink-0">
                  {item.avg_daily_usage}/day · {item.lead_time_days.toFixed(1)}d lead · {item.safety_stock} safety
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
