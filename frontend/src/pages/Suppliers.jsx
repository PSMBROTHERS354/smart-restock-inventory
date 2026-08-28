import { suppliersApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { useSort } from '../hooks/useSort'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { SortableHeader } from '../components/SortableHeader'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { formatNumber } from '../lib/format'

export default function Suppliers() {
  const { data, loading, error, reload } = useApi(() => suppliersApi.list(), [])
  const { sorted, sortKey, sortDir, toggleSort } = useSort(data, 'average_lead_time_days', 'asc')

  return (
    <div>
      <PageHeader title="Suppliers" description="Lead times and catalog coverage per supplier." />

      <Panel>
        {loading && <LoadingState />}
        {error && <ErrorState onRetry={reload} />}
        {!loading && !error && sorted.length === 0 && (
          <EmptyState title="No suppliers yet" description="Seed the database to populate suppliers." />
        )}

        {!loading && !error && sorted.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-separate border-spacing-y-1">
              <thead>
                <tr>
                  <SortableHeader label="Supplier" sortKey="name" activeKey={sortKey} dir={sortDir} onSort={toggleSort} className="px-3" />
                  <th className="text-left font-medium text-xs text-muted uppercase tracking-wide px-3">
                    Contact
                  </th>
                  <SortableHeader
                    label="Lead Time"
                    sortKey="average_lead_time_days"
                    activeKey={sortKey}
                    dir={sortDir}
                    onSort={toggleSort}
                    className="px-3"
                  />
                  <SortableHeader
                    label="Products"
                    sortKey="product_count"
                    activeKey={sortKey}
                    dir={sortDir}
                    onSort={toggleSort}
                    className="px-3"
                  />
                </tr>
              </thead>
              <tbody>
                {sorted.map((s) => (
                  <tr key={s.id} className="bg-slate-50/60 hover:bg-slate-100/70 transition-colors">
                    <td className="px-3 py-3 rounded-l-xl font-medium text-ink">{s.name}</td>
                    <td className="px-3 text-muted text-xs">{s.contact_email || '—'}</td>
                    <td className="px-3 font-mono text-ink">{s.average_lead_time_days.toFixed(1)}d</td>
                    <td className="px-3 rounded-r-xl font-mono text-ink">{formatNumber(s.product_count)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  )
}
