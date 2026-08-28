export const COLORS = {
  cobalt: '#2F6FED',
  coral: '#E8543A',
  amber: '#F5A623',
  teal: '#14919B',
  violet: '#8B5CF6',
}

export const SEVERITY_META = {
  critical: { color: COLORS.coral, label: 'Critical' },
  warning: { color: COLORS.amber, label: 'Warning' },
  info: { color: COLORS.cobalt, label: 'Info' },
}

export function getSeverityMeta(severity) {
  return SEVERITY_META[severity] || { color: '#6B7688', label: severity || 'Unknown' }
}

export const ALERT_STATUS_META = {
  active: { color: COLORS.coral, label: 'Active' },
  resolved: { color: COLORS.teal, label: 'Resolved' },
  dismissed: { color: '#6B7688', label: 'Dismissed' },
}

export function getAlertStatusMeta(status) {
  return ALERT_STATUS_META[status] || { color: '#6B7688', label: status || 'Unknown' }
}

export const ALERT_TYPE_LABELS = {
  low_stock: 'Low Stock',
  stockout: 'Stockout',
  anomaly: 'Anomaly',
  reorder: 'Reorder',
}

export const ANOMALY_TYPE_META = {
  spike: { color: COLORS.coral, label: 'Spike', direction: 'above expected' },
  drop_to_zero: { color: COLORS.violet, label: 'Drop to Zero', direction: 'below expected' },
}

export function getAnomalyTypeMeta(anomalyType) {
  return ANOMALY_TYPE_META[anomalyType] || { color: '#6B7688', label: anomalyType || 'Unknown', direction: '' }
}

export function stockLevelColor(currentStock, threshold) {
  if (currentStock <= 0) return COLORS.coral
  if (currentStock <= threshold) return COLORS.amber
  return COLORS.teal
}

export function stockLevelLabel(currentStock, threshold) {
  if (currentStock <= 0) return 'Stockout'
  if (currentStock <= threshold) return 'Low'
  return 'Healthy'
}
