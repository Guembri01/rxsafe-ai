import React, { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { LayoutDashboard, User, AlertTriangle, Pill, BarChart3, LogOut } from 'lucide-react'
import { useAuthStore } from '../store/authStore'

const navItems = [
  { path: '/', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/patients', label: 'Patients', icon: User },
  { path: '/alerts', label: 'Alerts', icon: AlertTriangle },
  { path: '/interactions', label: 'Interactions DB', icon: Pill },
  { path: '/analytics', label: 'Analytics', icon: BarChart3 },
]

export default function Layout({ children }: { children: React.ReactNode }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout } = useAuthStore()
  const [collapsed, setCollapsed] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="flex h-screen overflow-hidden bg-gray-950">
      {/* Sidebar */}
      <aside
        className={`${collapsed ? 'w-16' : 'w-64'} flex flex-col bg-gray-900 border-r border-gray-800 transition-all duration-200`}
      >
        {/* Logo */}
        <div className="flex items-center gap-3 px-4 py-4 border-b border-gray-800">
          <div className="w-8 h-8 rounded-lg bg-teal-700 flex items-center justify-center text-white font-bold text-sm flex-shrink-0">
            Rx
          </div>
          {!collapsed && (
            <div>
              <div className="text-teal-400 font-bold text-sm">RxSafe AI</div>
              <div className="text-gray-500 text-xs">DDI Detection</div>
            </div>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="ml-auto text-gray-500 hover:text-gray-300 text-xs transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-inset rounded"
          >
            {collapsed ? '▶' : '◀'}
          </button>
        </div>

        {/* Nav */}
        <nav className="flex-1 py-4 space-y-1 px-2 overflow-y-auto">
          {navItems.map((item) => {
            const active = location.pathname === item.path || (item.path !== '/' && location.pathname.startsWith(item.path))
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors duration-150 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-inset ${
                  active
                    ? 'bg-teal-900/40 text-teal-300 border border-teal-800/60'
                    : 'text-gray-400 hover:bg-gray-800 hover:text-gray-200'
                }`}
              >
                <item.icon size={18} className="shrink-0" />
                {!collapsed && <span>{item.label}</span>}
              </Link>
            )
          })}
        </nav>

        {/* User */}
        <div className="px-4 py-4 border-t border-gray-800">
          {!collapsed && (
            <div className="mb-2">
              <div className="text-gray-300 text-xs font-medium truncate">{user?.full_name}</div>
              <div className="text-gray-500 text-xs truncate">{user?.role?.replace(/_/g, ' ')}</div>
            </div>
          )}
          <button
            onClick={handleLogout}
            aria-label="Logout"
            className="flex items-center gap-2 text-gray-500 hover:text-gray-300 border border-transparent hover:border-gray-700 rounded-lg px-2 py-1.5 text-xs w-full transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-inset"
          >
            <LogOut size={14} className="shrink-0" />
            {!collapsed && 'Logout'}
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto bg-gray-950">
        {children}
      </main>
    </div>
  )
}
