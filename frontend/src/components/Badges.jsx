import { getSeverityMeta, getAlertStatusMeta, ALERT_TYPE_LABELS } from '../lib/status'

export function SeverityBadge({ severity }) {
  const { color, label } = getSeverityMeta(severity)
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
      style={{ backgroundColor: `${color}1A`, color }}
    >
      <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: color }} />
      {label}
    </span>
  )
}

export function AlertStatusBadge({ status }) {
  const { color, label } = getAlertStatusMeta(status)
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
      style={{ backgroundColor: `${color}1A`, color }}
    >
      {label}
    </span>
  )
}

export function AlertTypeLabel({ type }) {
  return <span className="text-xs font-medium text-muted">{ALERT_TYPE_LABELS[type] || type}</span>
}

export function StockPill({ label, color }) {
  return (
    <span
      className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold"
      style={{ backgroundColor: `${color}1A`, color }}
    >
      {label}
    </span>
  )
}
