import { useMemo } from 'react'
import { TrendingUp, TrendingDown } from 'lucide-react'
import { productsApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { PageHeader } from '../components/PageHeader'
import { CategoryBadge } from '../components/CategoryBadge'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { getCategoryMeta, CATEGORY_ORDER } from '../lib/categories'
import { stockLevelColor, stockLevelLabel, COLORS } from '../lib/status'
import { formatNumber, formatCurrency } from '../lib/format'

function StockBar({ current, threshold }) {
  const color = stockLevelColor(current, threshold)
  const capacity = Math.max(current, threshold * 2, 1)
  const pct = Math.min(100, Math.round((current / capacity) * 100))
  return (
    <div className="w-full h-1.5 rounded-full bg-slate-100 overflow-hidden">
      <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, backgroundColor: color }} />
    </div>
  )
}

function AnomalyBadge({ anomalySummary }) {
  if (!anomalySummary || anomalySummary.count === 0) return null
  const hasSpike = anomalySummary.anomalies.some((a) => a.anomaly_type === 'spike')
  const color = hasSpike ? COLORS.coral : COLORS.violet
  const Icon = hasSpike ? TrendingUp : TrendingDown
  return (
    <span
      className="inline-flex items-center gap-1 shrink-0 text-[10px] font-semibold px-2 py-0.5 rounded-full"
      style={{ backgroundColor: `${color}1A`, color }}
      title={`${anomalySummary.count} anomal${anomalySummary.count === 1 ? 'y' : 'ies'} detected`}
    >
      <Icon size={10} />
      {anomalySummary.count}
    </span>
  )
}

function ProductCard({ product, anomalySummary }) {
  const color = stockLevelColor(product.current_stock, product.reorder_threshold)
  return (
    <div className="bg-panel rounded-2xl border border-slate-200/80 shadow-sm p-4 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium text-sm text-ink truncate">{product.name}</p>
          <p className="font-mono text-[11px] text-muted">{product.sku}</p>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <AnomalyBadge anomalySummary={anomalySummary} />
          <span
            className="text-[10px] font-semibold px-2 py-0.5 rounded-full"
            style={{ backgroundColor: `${color}1A`, color }}
          >
            {stockLevelLabel(product.current_stock, product.reorder_threshold)}
          </span>
        </div>
      </div>

      <div>
        <div className="flex items-baseline justify-between mb-1.5">
          <span className="font-mono font-semibold text-ink text-lg">{formatNumber(product.current_stock)}</span>
          <span className="text-[11px] text-muted">threshold {formatNumber(product.reorder_threshold)}</span>
        </div>
        <StockBar current={product.current_stock} threshold={product.reorder_threshold} />
      </div>

      <div className="flex items-center justify-between text-[11px] text-muted pt-1 border-t border-slate-100">
        <span className="truncate">{product.supplier_name || 'Unknown supplier'}</span>
        <span className="font-mono">{formatCurrency(product.unit_cost)}</span>
      </div>
    </div>
  )
}

export default function Products() {
  const { data, loading, error, reload } = useApi(() => productsApi.list({ limit: 500 }), [])
  // Anomaly counts are secondary/decorative on this page, so fetch them
  // independently and don't block the product grid on them.
  const anomalies = useApi(() => productsApi.allAnomalies(), [])

  const anomaliesByProductId = useMemo(() => {
    const map = new Map()
    for (const item of anomalies.data?.items || []) map.set(item.product_id, item)
    return map
  }, [anomalies.data])

  const grouped = useMemo(() => {
    if (!data) return []
    const byCategory = {}
    for (const p of data) {
      byCategory[p.category] = byCategory[p.category] || []
      byCategory[p.category].push(p)
    }
    const order = [...CATEGORY_ORDER, ...Object.keys(byCategory).filter((c) => !CATEGORY_ORDER.includes(c))]
    return order.filter((c) => byCategory[c]?.length).map((category) => ({
      category,
      products: byCategory[category].sort((a, b) => a.name.localeCompare(b.name)),
    }))
  }, [data])

  return (
    <div>
      <PageHeader
        title="Products by Category"
        description={data ? `${data.length} products across ${grouped.length} categories.` : undefined}
      />

      {loading && <LoadingState />}
      {error && <ErrorState onRetry={reload} />}
      {!loading && !error && grouped.length === 0 && (
        <EmptyState title="No products yet" description="Seed the database to populate the catalog." />
      )}

      {!loading &&
        !error &&
        grouped.map(({ category, products }) => {
          const { color } = getCategoryMeta(category)
          return (
            <section key={category} className="mb-8">
              <div className="flex items-center gap-3 mb-3">
                <CategoryBadge category={category} size={32} />
                <div>
                  <h2 className="font-display font-semibold text-base text-ink">{category}</h2>
                  <p className="text-xs text-muted">{products.length} products</p>
                </div>
                <span className="flex-1 h-px" style={{ backgroundColor: `${color}33` }} />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                {products.map((p) => (
                  <ProductCard key={p.id} product={p} anomalySummary={anomaliesByProductId.get(p.id)} />
                ))}
              </div>
            </section>
          )
        })}
    </div>
  )
}
