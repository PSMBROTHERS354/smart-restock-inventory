export function Panel({ title, action, children, className = '' }) {
  return (
    <section className={`bg-panel rounded-2xl border border-slate-200/80 shadow-sm ${className}`}>
      {(title || action) && (
        <header className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          {title && <h2 className="font-display font-semibold text-base text-ink">{title}</h2>}
          {action}
        </header>
      )}
      <div className="p-5">{children}</div>
    </section>
  )
}
