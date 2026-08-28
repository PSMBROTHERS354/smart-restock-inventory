import { useState } from 'react'
import { alertsApi } from '../api/client'
import { useApi } from '../hooks/useApi'
import { PageHeader } from '../components/PageHeader'
import { SeverityBadge, AlertStatusBadge, AlertTypeLabel } from '../components/Badges'
import { LoadingState, ErrorState, EmptyState } from '../components/States'
import { getSeverityMeta } from '../lib/status'
import { formatDateTime } from '../lib/format'

const SEVERITIES = ['all', 'critical', 'warning', 'info']
const STATUSES = ['all', 'active', 'resolved', 'dismissed']

function FilterPill({ active, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-1.5 rounded-full text-xs font-medium capitalize transition-colors ${
        active ? 'bg-cobalt text-white' : 'bg-slate-100 text-muted hover:bg-slate-200'
      }`}
    >
      {children}
    </button>
  )
}

export default function Alerts() {
  const [severity, setSeverity] = useState('all')
  const [status, setStatus] = useState('all')

  const params = {
    limit: 200,
    ...(severity !== 'all' && { severity }),
    ...(status !== 'all' ? { status } : { active_only: false }),
  }

  const { data, loading, error, reload } = useApi(() => alertsApi.list(params), [severity, status])

  return (
    <div>
      <PageHeader title="Alerts" description="Threshold breaches, stockouts, and their resolution history." />

      <div className="flex flex-wrap items-center gap-4 mb-5">
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-medium text-muted mr-1">Severity</span>
          {SEVERITIES.map((s) => (
            <FilterPill key={s} active={severity === s} onClick={() => setSeverity(s)}>
              {s}
            </FilterPill>
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          <span className="text-xs font-medium text-muted mr-1">Status</span>
          {STATUSES.map((s) => (
            <FilterPill key={s} active={status === s} onClick={() => setStatus(s)}>
              {s}
            </FilterPill>
          ))}
        </div>
      </div>

      {loading && <LoadingState />}
      {error && <ErrorState onRetry={reload} />}
      {!loading && !error && data?.length === 0 && (
        <EmptyState title="No active alerts — inventory is healthy" description="Try a different filter to see resolved alerts." />
      )}

      {!loading && !error && data?.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          {data.map((a) => {
            const { color } = getSeverityMeta(a.severity)
            return (
              <div
                key={a.id}
                className="bg-panel rounded-2xl border-l-4 shadow-sm p-4"
                style={{ borderLeftColor: color }}
              >
                <div className="flex items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={a.severity} />
                    <AlertTypeLabel type={a.alert_type} />
                  </div>
                  <AlertStatusBadge status={a.status} />
                </div>
                <p className="text-sm font-medium text-ink">{a.message}</p>
                {a.explanation && <p className="text-xs text-muted mt-1 leading-relaxed">{a.explanation}</p>}
                <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-100 text-[11px] text-muted">
                  <span>Triggered {formatDateTime(a.triggered_at)}</span>
                  {a.resolved_at && <span>Resolved {formatDateTime(a.resolved_at)}</span>}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
