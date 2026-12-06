import { Menu, RefreshCw } from 'lucide-react'
import { useLocation } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { NAV_MODULES, SYSTEM_NAV } from '@/config/navigation'
import { cn } from '@/lib/utils'
import type { SystemHealth } from '@/types/api'
import { ConnectionIndicator } from './ConnectionIndicator'
import { AccountMenu } from '@/components/account/AccountMenu'

function useCurrentModule() {
  const { pathname } = useLocation()
  const all = [...NAV_MODULES, SYSTEM_NAV]
  return (
    all.find((m) => m.path !== '/' && pathname.startsWith(m.path)) ??
    all.find((m) => m.path === pathname) ??
    null
  )
}

export function Topbar({
  health,
  error,
  loading,
  refreshing,
  onRefresh,
  onOpenMobileNav,
}: {
  health: SystemHealth | null
  error: string | null
  loading: boolean
  refreshing: boolean
  onRefresh: () => void
  onOpenMobileNav: () => void
}) {
  const current = useCurrentModule()

  return (
    <header className="flex h-topbar shrink-0 items-center justify-between gap-3 border-b border-line bg-surface/90 px-3 backdrop-blur">
      <div className="flex min-w-0 items-center gap-2">
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          onClick={onOpenMobileNav}
          aria-label="Open navigation"
        >
          <Menu className="h-4 w-4" aria-hidden />
        </Button>
        <h1 className="truncate text-sm font-semibold text-content">
          {current?.label ?? 'SwingPilot AI'}
        </h1>
        {current && !current.available ? (
          <Badge variant="outline">Step {current.phase}</Badge>
        ) : null}
      </div>

      <div className="flex items-center gap-2">
        <ConnectionIndicator health={health} error={error} loading={loading} />
        <Button
          variant="ghost"
          size="icon"
          onClick={onRefresh}
          aria-label="Refresh system status"
          disabled={refreshing}
        >
          <RefreshCw className={cn('h-3.5 w-3.5', refreshing && 'animate-spin')} aria-hidden />
        </Button>
        <AccountMenu />
      </div>
    </header>
  )
}
