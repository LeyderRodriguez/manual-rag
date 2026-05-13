import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { cn } from '@/lib/utils'

interface NavItemProps {
  to: string
  icon: string
  label: string
}

function NavItem({ to, icon, label }: NavItemProps) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) =>
        cn(
          'flex items-center gap-3 px-4 py-3 rounded-lg transition-all duration-200 font-medium',
          isActive
            ? 'text-primary bg-primary/10 font-bold'
            : 'text-on-surface-variant hover:bg-surface-variant/20 hover:text-on-surface',
        )
      }
    >
      <span className="material-symbols-outlined">{icon}</span>
      <span className="text-sm tracking-widest uppercase font-bold">{label}</span>
    </NavLink>
  )
}

export default function Layout() {
  const navigate = useNavigate()

  return (
    <div className="flex min-h-screen">
      {/* Sidebar */}
      <aside className="fixed left-0 top-0 h-screen w-72 flex flex-col py-6 px-3 border-r border-outline-variant/30 bg-surface-container-low z-50">
        {/* Logo */}
        <div className="px-3 mb-10">
          <h1 className="text-xl font-bold text-primary">TechRAG Alpha</h1>
          <p className="text-sm text-on-surface-variant/60 mt-0.5">Technical Manual Retrieval</p>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 px-1">
          <NavItem to="/query" icon="search" label="Query Hub" />
          <NavItem to="/documents" icon="description" label="Documents" />
          <NavItem to="/settings" icon="settings" label="Settings" />
          <NavItem to="/support" icon="help" label="Support" />
        </nav>

        {/* Add Manual CTA */}
        <div className="px-2 mb-6">
          <button
            onClick={() => navigate('/documents/add')}
            className="w-full py-3 rounded-lg bg-primary text-on-primary font-bold text-sm tracking-widest uppercase hover:brightness-110 transition-all flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[20px]">add</span>
            Add Manual
          </button>
        </div>
      </aside>

      {/* Main canvas */}
      <main className="flex-1 ml-72 flex flex-col min-h-screen scrollbar-thin overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
