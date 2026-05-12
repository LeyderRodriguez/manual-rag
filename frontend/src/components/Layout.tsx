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
          'flex items-center gap-3 px-4 py-3 rounded-full transition-all duration-200 font-medium',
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
      <aside className="fixed left-0 top-0 h-screen w-72 flex flex-col py-6 px-1 border-r border-outline-variant bg-surface-dim/80 backdrop-blur-xl z-50">
        {/* Logo */}
        <div className="px-6 mb-10">
          <h1 className="text-xl font-bold text-primary">TechRAG Alpha</h1>
          <p className="text-sm text-on-surface-variant/70 mt-0.5">Technical Manual Retrieval</p>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 px-2">
          <NavItem to="/query" icon="search_spark" label="Query Hub" />
          <NavItem to="/documents" icon="description" label="Documents" />
        </nav>

        {/* Add Manual CTA */}
        <div className="px-4 mb-8">
          <button
            onClick={() => navigate('/documents/add')}
            className="w-full py-3 rounded-full bg-primary text-on-primary font-bold text-sm tracking-widest uppercase hover:brightness-110 transition-all blue-glow flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[20px]">add</span>
            Add Manual
          </button>
        </div>

        {/* Footer links */}
        <div className="px-2 space-y-1 border-t border-outline-variant pt-4">
          <button
            className="w-full flex items-center gap-3 px-4 py-2 rounded-full text-on-surface-variant hover:bg-surface-variant/20 hover:text-on-surface transition-colors"
          >
            <span className="material-symbols-outlined">settings</span>
            <span className="text-sm tracking-widest uppercase font-bold">Settings</span>
          </button>
          <button
            className="w-full flex items-center gap-3 px-4 py-2 rounded-full text-on-surface-variant hover:bg-surface-variant/20 hover:text-on-surface transition-colors"
          >
            <span className="material-symbols-outlined">help</span>
            <span className="text-sm tracking-widest uppercase font-bold">Support</span>
          </button>
        </div>
      </aside>

      {/* Main canvas */}
      <main className="flex-1 ml-72 flex flex-col min-h-screen scrollbar-thin overflow-y-auto">
        <Outlet />
      </main>

      {/* Ambient glow decorations */}
      <div className="fixed bottom-0 right-0 w-[500px] h-[500px] bg-primary/5 rounded-full blur-[120px] pointer-events-none -z-10" />
      <div className="fixed top-0 left-72 w-[300px] h-[300px] bg-primary/5 rounded-full blur-[100px] pointer-events-none -z-10" />
    </div>
  )
}
