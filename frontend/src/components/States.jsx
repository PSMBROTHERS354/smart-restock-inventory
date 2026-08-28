import { Loader2, AlertTriangle, Inbox } from 'lucide-react'

export function LoadingState({ label = 'Loading…' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 text-muted">
      <Loader2 className="animate-spin" size={22} />
      <p className="text-sm">{label}</p>
    </div>
  )
}

export function ErrorState({ message = "Couldn't reach the API.", onRetry }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 text-center">
      <span className="w-10 h-10 rounded-full bg-coral/10 flex items-center justify-center text-coral">
        <AlertTriangle size={20} />
      </span>
      <p className="text-sm text-ink font-medium">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-1 text-sm font-medium text-cobalt hover:underline"
          type="button"
        >
          Try again
        </button>
      )}
    </div>
  )
}

export function EmptyState({ title = 'Nothing here yet', description, icon: Icon = Inbox }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 text-center px-6">
      <span className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center text-muted">
        <Icon size={20} />
      </span>
      <p className="text-sm text-ink font-medium">{title}</p>
      {description && <p className="text-sm text-muted max-w-sm">{description}</p>}
    </div>
  )
}
