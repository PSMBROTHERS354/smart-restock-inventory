import { ArrowUp, ArrowDown, ChevronsUpDown } from 'lucide-react'

export function SortableHeader({ label, sortKey, activeKey, dir, onSort, className = '' }) {
  const isActive = sortKey === activeKey
  return (
    <th className={`text-left font-medium text-xs text-muted uppercase tracking-wide ${className}`}>
      <button
        type="button"
        onClick={() => onSort(sortKey)}
        className={`flex items-center gap-1 hover:text-ink transition-colors ${isActive ? 'text-ink' : ''}`}
      >
        {label}
        {isActive ? (
          dir === 'asc' ? (
            <ArrowUp size={12} />
          ) : (
            <ArrowDown size={12} />
          )
        ) : (
          <ChevronsUpDown size={12} className="opacity-40" />
        )}
      </button>
    </th>
  )
}
