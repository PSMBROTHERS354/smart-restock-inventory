import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Boxes,
  Truck,
  Bell,
  PackageSearch,
  PackagePlus,
  TrendingUp,
  Activity,
  Radio,
} from 'lucide-react'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/products', label: 'Products', icon: Boxes },
  { to: '/suppliers', label: 'Suppliers', icon: Truck },
  { to: '/recommendations', label: 'Recommendations', icon: PackagePlus },
  { to: '/alerts', label: 'Alerts', icon: Bell },
  { to: '/anomalies', label: 'Anomalies', icon: TrendingUp },
  { to: '/restocks', label: 'Restocks', icon: PackageSearch },
  { to: '/simulation', label: 'Simulation', icon: Activity },
]

export function Sidebar() {
  return (
    <aside className="w-60 shrink-0 h-screen sticky top-0 bg-panel border-r border-slate-200 flex flex-col">
      <div className="px-5 py-6 flex items-center gap-2.5">
        <span className="w-9 h-9 rounded-xl bg-cobalt flex items-center justify-center shadow-sm shadow-cobalt/30">
          <Radio className="text-white" size={18} strokeWidth={2.25} />
        </span>
        <div className="leading-tight">
          <p className="font-display font-semibold text-[15px] text-ink">Restock</p>
          <p className="text-[11px] text-muted">Inventory Console</p>
        </div>
      </div>

      <nav className="flex-1 px-3 space-y-1 mt-2">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-cobalt/10 text-cobalt'
                  : 'text-muted hover:bg-slate-100 hover:text-ink'
              }`
            }
          >
            <Icon size={18} strokeWidth={2} />
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="px-5 py-4 text-[11px] text-muted border-t border-slate-100">
        Smart Restock Inventory Alert System
      </div>
    </aside>
  )
}
