import { useEffect, useState } from 'react'
import { Check, Copy } from 'lucide-react'
import { cn } from '@/lib/utils'

/** Copies a command to the clipboard and confirms it, so nothing has to be retyped. */
export function CopyButton({ value, className }: { value: string; className?: string }) {
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!copied) return
    const t = window.setTimeout(() => setCopied(false), 1800)
    return () => window.clearTimeout(t)
  }, [copied])

  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
    } catch {
      // Clipboard blocked (insecure context or denied permission): stay silent
      // rather than claiming a copy that did not happen.
      setCopied(false)
    }
  }

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={copied ? 'Copied' : `Copy "${value}"`}
      className={cn(
        'inline-flex shrink-0 items-center gap-1 rounded border border-line px-2 py-1 text-2xs font-medium text-content-muted transition-colors hover:border-accent/40 hover:bg-accent-soft hover:text-accent-deep',
        className,
      )}
    >
      {copied ? (
        <>
          <Check className="h-3 w-3 text-bull" aria-hidden />
          Copied
        </>
      ) : (
        <>
          <Copy className="h-3 w-3" aria-hidden />
          Copy
        </>
      )}
    </button>
  )
}
