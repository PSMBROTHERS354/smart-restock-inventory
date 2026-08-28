export function KpiCard({ label, value, icon: Icon, color = '#2F6FED', suffix }) {
  return (
    <div
      className="bg-panel rounded-2xl border-l-4 shadow-sm p-5 flex items-start justify-between"
      style={{ borderLeftColor: color }}
    >
      <div>
        <p className="text-xs font-medium text-muted uppercase tracking-wide">{label}</p>
        <p className="font-mono font-semibold text-2xl text-ink mt-2">
          {value}
          {suffix && <span className="text-sm text-muted font-sans ml-1">{suffix}</span>}
        </p>
      </div>
      {Icon && (
        <span
          className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
          style={{ backgroundColor: `${color}1A`, color }}
        >
          <Icon size={20} strokeWidth={2.25} />
        </span>
      )}
    </div>
  )
}
