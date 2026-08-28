import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { AiAssistant } from './AiAssistant'

export function Layout() {
  return (
    <div className="flex min-h-screen bg-bg">
      <Sidebar />
      <main className="flex-1 min-w-0 px-8 py-7">
        <Outlet />
      </main>
      <AiAssistant />
    </div>
  )
}
