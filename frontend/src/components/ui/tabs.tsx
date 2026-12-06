import * as React from 'react'
import { cn } from '@/lib/utils'

export interface TabItem<T extends string> {
  id: T
  label: React.ReactNode
  icon?: React.ReactNode
}

interface TabBarProps<T extends string> {
  tabs: readonly TabItem<T>[]
  active: T
  onChange: (id: T) => void
  className?: string
  ariaLabel?: string
}

/**
 * Shared tab strip with consistent hover lift, sage highlight, animated accent
 * indicator bar, and active selection across every tabbed view.
 */
export function TabBar<T extends string>({
  tabs,
  active,
  onChange,
  className,
  ariaLabel,
}: TabBarProps<T>) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        'flex flex-wrap items-center gap-1.5 border-b border-line pb-2',
        className,
      )}
    >
      {tabs.map((tab) => {
        const isActive = tab.id === active
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onChange(tab.id)}
            className={cn(
              'group relative inline-flex cursor-pointer select-none items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-all duration-150 ease-out active:scale-[0.98]',
              isActive
                ? 'border-accent bg-accent font-semibold text-white shadow-sm'
                : 'border-transparent text-content-muted hover:-translate-y-0.5 hover:border-accent/35 hover:bg-accent-soft hover:text-accent-deep hover:shadow-sm',
            )}
          >
            {tab.icon ? (
              <span
                className={cn(
                  'inline-flex shrink-0 transition-transform duration-150',
                  !isActive && 'group-hover:scale-110',
                )}
              >
                {tab.icon}
              </span>
            ) : null}
            <span>{tab.label}</span>
            <span
              aria-hidden
              className={cn(
                'pointer-events-none absolute inset-x-2.5 -bottom-[9px] h-0.5 rounded-full transition-all duration-200',
                isActive
                  ? 'scale-x-100 bg-accent opacity-100'
                  : 'scale-x-0 bg-accent/70 opacity-0 group-hover:scale-x-100 group-hover:opacity-100',
              )}
            />
          </button>
        )
      })}
    </div>
  )
}
