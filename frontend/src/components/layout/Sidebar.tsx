import { NavLink } from 'react-router-dom'
import { ChevronRight, Lock, PanelLeftClose, PanelLeftOpen, Pin, PinOff } from 'lucide-react'
import { NAV_MODULES, SYSTEM_NAV, UNIVERSE_NAV, type NavModule } from '@/config/navigation'
import { Tooltip } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

function NavRow({
  module,
  collapsed,
  onNavigate,
}: {
  module: NavModule
  collapsed: boolean
  onNavigate?: () => void
}) {
  const Icon = module.icon

  const row = (
    <NavLink
      to={module.path}
      end={module.path === '/'}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group relative mx-2 my-0.5 flex items-center gap-2.5 rounded-lg border px-2.5 py-2 text-xs font-medium transition-all duration-150 ease-out active:scale-[0.98]',
          isActive
            ? 'border-accent-deep/20 bg-accent text-white shadow-sm hover:bg-accent-deep'
            : 'border-transparent text-content-muted hover:border-accent/40 hover:bg-accent-soft hover:text-accent-deep hover:shadow-sm',
          collapsed
            ? 'mx-1.5 justify-center px-0 py-2 hover:scale-105'
            : 'hover:translate-x-0.5',
        )
      }
    >
      {({ isActive }) => (
        <>
          {!collapsed && (
            <span
              aria-hidden
              className={cn(
                'absolute left-0 top-1.5 bottom-1.5 w-1 rounded-r-full transition-all duration-150',
                isActive
                  ? 'scale-y-100 bg-white/90 opacity-100'
                  : 'scale-y-50 bg-accent opacity-0 group-hover:scale-y-100 group-hover:opacity-100',
              )}
            />
          )}
          <Icon
            className={cn(
              'h-4 w-4 shrink-0 transition-transform duration-150',
              !isActive && 'group-hover:scale-110 group-hover:text-accent-deep',
            )}
            aria-hidden
          />
          {!collapsed && (
            <>
              <span className="min-w-0 flex-1 truncate">{module.label}</span>
              {module.available ? (
                !isActive && (
                  <ChevronRight
                    className="h-3 w-3 shrink-0 -translate-x-1 text-accent opacity-0 transition-all duration-150 group-hover:translate-x-0 group-hover:opacity-100"
                    aria-hidden
                  />
                )
              ) : (
                <span
                  className={cn(
                    'flex shrink-0 items-center gap-0.5 text-2xs transition-colors',
                    isActive
                      ? 'text-white/75'
                      : 'text-content-faint group-hover:text-accent-deep/80',
                  )}
                  title={`Planned for step ${module.phase}`}
                >
                  <Lock className="h-2.5 w-2.5" aria-hidden />
                  P{module.phase}
                </span>
              )}
            </>
          )}
        </>
      )}
    </NavLink>
  )

  if (!collapsed) return row

  return (
    <Tooltip
      content={
        <span>
          {module.label}
          {module.available ? '' : ` · step ${module.phase}`}
        </span>
      }
    >
      <div>{row}</div>
    </Tooltip>
  )
}

export function Sidebar({
  collapsed,
  onToggle,
  pinned,
  onNavigate,
  className,
}: {
  collapsed: boolean
  onToggle: () => void
  pinned?: boolean
  onNavigate?: () => void
  className?: string
}) {
  const toggleLabel = collapsed
    ? 'Expand sidebar'
    : pinned === undefined
      ? 'Collapse sidebar'
      : pinned
        ? 'Unpin and auto-contract sidebar'
        : 'Pin sidebar open'

  return (
    <nav
      aria-label="Main navigation"
      className={cn(
        'flex h-full flex-col overflow-hidden border-r border-line bg-surface transition-[width,box-shadow,border-color] duration-200 ease-out',
        collapsed ? 'w-sidebar-collapsed' : 'w-sidebar',
        className,
      )}
    >
      {/* Logo / wordmark */}
      <div
        className={cn(
          'flex h-topbar shrink-0 items-center border-b border-line px-4 transition-all duration-200',
          collapsed && 'justify-center px-0',
        )}
      >
        {collapsed ? (
          <span className="rounded-md bg-accent px-1.5 py-1 font-mono text-2xs font-bold text-white shadow-sm transition-transform duration-150 hover:scale-105">
            SP
          </span>
        ) : (
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold tracking-tight text-content">
              SwingPilot <span className="text-accent">AI</span>
            </div>
            <div className="truncate text-2xs text-content-faint">Indian stocks · swing trades</div>
          </div>
        )}
      </div>

      {/* Nav items */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden py-3">
        {!collapsed && (
          <div className="label-eyebrow px-4 pb-2 pt-1 tracking-widest text-content-faint/80">
            Areas
          </div>
        )}
        {NAV_MODULES.map((module) => (
          <NavRow
            key={module.path}
            module={module}
            collapsed={collapsed}
            onNavigate={onNavigate}
          />
        ))}

        {!collapsed && (
          <div className="label-eyebrow px-4 pb-2 pt-5 tracking-widest text-content-faint/80">
            Tools
          </div>
        )}
        {collapsed && <div className="mx-auto my-3 h-px w-6 bg-line" />}
        <NavRow module={UNIVERSE_NAV} collapsed={collapsed} onNavigate={onNavigate} />

        {!collapsed && (
          <div className="label-eyebrow px-4 pb-2 pt-5 tracking-widest text-content-faint/80">
            Diagnostics
          </div>
        )}
        {collapsed && <div className="mx-auto my-3 h-px w-6 bg-line" />}
        <NavRow module={SYSTEM_NAV} collapsed={collapsed} onNavigate={onNavigate} />
      </div>

      {/* Pin / collapse toggle */}
      <div className="shrink-0 border-t border-line p-2">
        <button
          type="button"
          onClick={onToggle}
          aria-label={toggleLabel}
          title={toggleLabel}
          className={cn(
            'group flex w-full items-center rounded-lg border border-transparent px-2 py-2 text-2xs text-content-faint transition-all duration-150',
            'hover:border-accent/30 hover:bg-accent-soft hover:text-accent-deep hover:shadow-sm active:scale-[0.98]',
            collapsed && 'justify-center',
          )}
        >
          {collapsed ? (
            <PanelLeftOpen
              className="h-4 w-4 transition-transform duration-150 group-hover:scale-110"
              aria-hidden
            />
          ) : pinned === undefined ? (
            <>
              <PanelLeftClose
                className="h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-110"
                aria-hidden
              />
              <span className="ml-1.5">Collapse</span>
            </>
          ) : pinned ? (
            <>
              <PinOff
                className="h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-110"
                aria-hidden
              />
              <span className="ml-1.5">Auto-hide</span>
            </>
          ) : (
            <>
              <Pin
                className="h-4 w-4 shrink-0 transition-transform duration-150 group-hover:scale-110"
                aria-hidden
              />
              <span className="ml-1.5">Pin open</span>
            </>
          )}
        </button>
      </div>
    </nav>
  )
}
