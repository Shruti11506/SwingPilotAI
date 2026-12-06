import { useEffect, useState } from 'react'
import { Outlet } from 'react-router-dom'
import { TooltipProvider } from '@/components/ui/tooltip'
import { useSystemHealth } from '@/hooks/useSystemHealth'
import { cn } from '@/lib/utils'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

const PINNED_KEY = 'swingpilot.sidebar.pinned'

export function AppShell() {
  const [pinned, setPinned] = useState(() => {
    try {
      return window.localStorage.getItem(PINNED_KEY) === '1'
    } catch {
      return false
    }
  })
  const [sidebarHovered, setSidebarHovered] = useState(false)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const health = useSystemHealth()

  useEffect(() => {
    try {
      window.localStorage.setItem(PINNED_KEY, pinned ? '1' : '0')
    } catch {
      // Private browsing or blocked storage: the preference simply is not kept.
    }
  }, [pinned])

  const desktopCollapsed = !pinned && !sidebarHovered

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex h-full overflow-hidden bg-base">
        {/* Desktop sidebar: contracts when away, expands & highlights on hover unless pinned open */}
        <div
          className={cn(
            'relative hidden shrink-0 transition-[width] duration-200 ease-out lg:block',
            pinned ? 'w-sidebar' : 'w-sidebar-collapsed',
          )}
          onMouseEnter={() => setSidebarHovered(true)}
          onMouseLeave={() => setSidebarHovered(false)}
          onFocus={() => setSidebarHovered(true)}
          onBlur={(e) => {
            if (!e.currentTarget.contains(e.relatedTarget)) {
              setSidebarHovered(false)
            }
          }}
        >
          <Sidebar
            collapsed={desktopCollapsed}
            pinned={pinned}
            onToggle={() => {
              setPinned((wasPinned) => {
                if (wasPinned) setSidebarHovered(false)
                return !wasPinned
              })
            }}
            className={cn(
              !pinned && 'absolute inset-y-0 left-0 z-30',
              !pinned && sidebarHovered && 'border-line-strong shadow-xl shadow-black/10',
            )}
          />
        </div>

        {/* Mobile drawer */}
        <div
          className={cn(
            'fixed inset-0 z-40 lg:hidden',
            mobileNavOpen ? 'pointer-events-auto' : 'pointer-events-none',
          )}
          aria-hidden={!mobileNavOpen}
        >
          <div
            className={cn(
              'absolute inset-0 bg-black/60 transition-opacity',
              mobileNavOpen ? 'opacity-100' : 'opacity-0',
            )}
            onClick={() => setMobileNavOpen(false)}
          />
          <div
            className={cn(
              'absolute left-0 top-0 h-full transition-transform',
              mobileNavOpen ? 'translate-x-0' : '-translate-x-full',
            )}
          >
            <Sidebar
              collapsed={false}
              onToggle={() => setMobileNavOpen(false)}
              onNavigate={() => setMobileNavOpen(false)}
            />
          </div>
        </div>

        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar
            health={health.data}
            error={health.error}
            loading={health.loading}
            refreshing={health.refreshing}
            onRefresh={health.refetch}
            onOpenMobileNav={() => setMobileNavOpen(true)}
          />
          <main className="min-h-0 flex-1 overflow-y-auto p-5 lg:p-6">
            <Outlet />
          </main>
        </div>
      </div>
    </TooltipProvider>
  )
}
