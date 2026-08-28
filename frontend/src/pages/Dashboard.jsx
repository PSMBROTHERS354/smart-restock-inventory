import { useMemo } from 'react'
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { Boxes, Bell, PackageSearch, DollarSign } from 'lucide-react'
import { productsApi, alertsApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { useSort } from '../hooks/useSort'
import { PageHeader } from '../components/PageHeader'
import { KpiCard } from '../components/KpiCard'
import { Panel } from '../components/Panel'
import { CategoryBadge } from '../components/CategoryBadge'
import { SeverityBadge } from '../components/Badges'
import { SortableHeader } from '../components/SortableHeader'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { getCategoryMeta } from '../lib/categories'
import { COLORS, stockLevelColor, stockLevelLabel } from '../lib/status'
import { formatNumber, formatCurrency, formatDays, timeAgo } from '../lib/format'

export default function Dashboard() {
  const products = useApi(() => productsApi.list({ limit: 500 }), [])
  const metrics = useApi(() => productsApi.reorderRecommendations({ only_needed: false }), [])
  const alerts = useApi(() => alertsApi.list({ limit: 200 }), [])

  const loading = products.loading || metrics.loading || alerts.loading
  const error = products.error || metrics.error || alerts.error

  const merged = useMemo(() => {
    if (!products.data || !metrics.data) return []
    const metricsById = new Map(metrics.data.items.map((m) => [m.product_id, m]))
    return products.data.map((p) => ({
      ...p,
      days_until_stockout: metricsById.get(p.id)?.days_until_stockout ?? null,
      needs_reorder: metricsById.get(p.id)?.needs_reorder ?? false,
    }))
  }, [products.data, metrics.data])

  const { sorted, sortKey, sortDir, toggleSort } = useSort(merged, 'days_until_stockout', 'asc')

  const stockValue = useMemo(
    () => (products.data || []).reduce((sum, p) => sum + p.unit_cost * p.current_stock, 0),
    [products.data],
  )

  const needingReorder = useMemo(
    () => (metrics.data?.items || []).filter((m) => m.needs_reorder).length,
    [metrics.data],
  )

  const categoryBreakdown = useMemo(() => {
    if (!products.data) return []
    const counts = {}
    for (const p of products.data) counts[p.category] = (counts[p.category] || 0) + 1
    return Object.entries(counts).map(([category, count]) => ({
      category,
      count,
      color: getCategoryMeta(category).color,
    }))
  }, [products.data])

  return (
    <div>
      <PageHeader title="Dashboard" description="Live overview of your inventory health." />

      {error && <ErrorState onRetry={() => window.location.reload()} />}

      {!error && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
            <KpiCard
              label="Total Products"
              value={loading ? '—' : formatNumber(products.data.length)}
              icon={Boxes}
              color={COLORS.cobalt}
            />
            <KpiCard
              label="Active Alerts"
              value={loading ? '—' : formatNumber(alerts.data?.length ?? 0)}
              icon={Bell}
              color={COLORS.coral}
            />
            <KpiCard
              label="Needing Reorder"
              value={loading ? '—' : formatNumber(needingReorder)}
              icon={PackageSearch}
              color={COLORS.amber}
            />
            <KpiCard
              label="Total Stock Value"
              value={loading ? '—' : formatCurrency(stockValue)}
              icon={DollarSign}
              color={COLORS.teal}
            />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <Panel title="Stock Levels" className="xl:col-span-2">
              {loading ? (
                <LoadingState />
              ) : sorted.length === 0 ? (
                <EmptyState title="No products yet" description="Seed the database to see stock levels here." />
              ) : (
                <div className="overflow-x-auto -mx-1">
                  <table className="w-full text-sm border-separate border-spacing-y-1">
                    <thead>
                      <tr>
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-1">
                          Product
                        </th>
                        <SortableHeader label="Stock" sortKey="current_stock" activeKey={sortKey} dir={sortDir} onSort={toggleSort} />
                        <SortableHeader label="Threshold" sortKey="reorder_threshold" activeKey={sortKey} dir={sortDir} onSort={toggleSort} />
                        <SortableHeader
                          label="Days to Stockout"
                          sortKey="days_until_stockout"
                          activeKey={sortKey}
                          dir={sortDir}
                          onSort={toggleSort}
                        />
                        <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-1">
                          Status
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {sorted.slice(0, 12).map((p) => {
                        const color = stockLevelColor(p.current_stock, p.reorder_threshold)
                        return (
                          <tr key={p.id} className="bg-slate-50/60 hover:bg-slate-100/70 transition-colors">
                            <td className="px-1 py-2.5 rounded-l-xl">
                              <div className="flex items-center gap-2.5">
                                <CategoryBadge category={p.category} size={28} />
                                <div className="min-w-0">
                                  <p className="font-medium text-ink truncate max-w-[220px]">{p.name}</p>
                                  <p className="font-mono text-[11px] text-muted">{p.sku}</p>
                                </div>
                              </div>
                            </td>
                            <td className="font-mono text-ink px-1">{formatNumber(p.current_stock)}</td>
                            <td className="font-mono text-muted px-1">{formatNumber(p.reorder_threshold)}</td>
                            <td className="font-mono text-ink px-1">{formatDays(p.days_until_stockout)}</td>
                            <td className="px-1 rounded-r-xl">
                              <span
                                className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold"
                                style={{ backgroundColor: `${color}1A`, color }}
                              >
                                {stockLevelLabel(p.current_stock, p.reorder_threshold)}
                              </span>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Panel>

            <Panel title="Products by Category">
              {loading ? (
                <LoadingState />
              ) : categoryBreakdown.length === 0 ? (
                <EmptyState title="No category data yet" />
              ) : (
                <div>
                  <ResponsiveContainer width="100%" height={220}>
                    <PieChart>
                      <Pie
                        data={categoryBreakdown}
                        dataKey="count"
                        nameKey="category"
                        innerRadius={55}
                        outerRadius={85}
                        paddingAngle={2}
                        stroke="none"
                      >
                        {categoryBreakdown.map((entry) => (
                          <Cell key={entry.category} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        formatter={(value, name) => [`${value} products`, name]}
                        contentStyle={{ borderRadius: 12, border: '1px solid #E2E8F0', fontSize: 12 }}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <ul className="grid grid-cols-2 gap-x-3 gap-y-1.5 mt-2">
                    {categoryBreakdown.map((c) => (
                      <li key={c.category} className="flex items-center gap-1.5 text-xs text-muted">
                        <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: c.color }} />
                        <span className="truncate">{c.category}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </Panel>
          </div>

          <Panel
            title="Live Alert Feed"
            className="mt-6"
            action={
              alerts.data?.length > 0 && (
                <span className="text-xs text-muted">{alerts.data.length} active</span>
              )
            }
          >
            {loading ? (
              <LoadingState />
            ) : (alerts.data || []).length === 0 ? (
              <EmptyState title="No active alerts — inventory is healthy" />
            ) : (
              <ul className="space-y-2">
                {alerts.data.slice(0, 8).map((a) => (
                  <li
                    key={a.id}
                    className="flex items-start justify-between gap-4 px-3 py-2.5 rounded-xl bg-slate-50/60"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <SeverityBadge severity={a.severity} />
                        <span className="text-[11px] text-muted">{timeAgo(a.triggered_at)}</span>
                      </div>
                      <p className="text-sm text-ink">{a.message}</p>
                      {a.explanation && <p className="text-xs text-muted mt-0.5">{a.explanation}</p>}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </>
      )}
    </div>
  )
}
