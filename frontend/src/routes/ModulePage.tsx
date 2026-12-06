import { PhasePlaceholder } from '@/components/states/phase-placeholder'
import type { NavModule } from '@/config/navigation'
import { useAppMeta } from '@/hooks/useSystemHealth'

/**
 * Generic page for a module that a later phase will deliver.
 *
 * Planned capabilities come from the backend roadmap, so this page cannot claim
 * features the backend does not list.
 */
export default function ModulePage({ module }: { module: NavModule }) {
  const meta = useAppMeta()
  const phase = meta.data?.phases.find((p) => p.number === module.phase)

  return <PhasePlaceholder module={module} capabilities={phase?.capabilities} />
}
