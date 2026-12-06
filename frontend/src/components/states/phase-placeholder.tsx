import { ArrowLeft, Clock, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import type { NavModule } from '@/config/navigation'

/**
 * The page for an area that has not been built yet.
 *
 * It shows what the area will do and where it sits in the plan, and no numbers,
 * charts or signals at all — because there is no data behind it yet.
 */
export function PhasePlaceholder({
  module,
  capabilities,
}: {
  module: NavModule
  capabilities?: string[]
}) {
  const Icon = module.icon

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <Link
        to="/"
        className="inline-flex items-center gap-1.5 text-xs text-content-muted transition-colors hover:text-accent"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
        Back to overview
      </Link>

      <Card>
        <CardHeader>
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="rounded-md bg-accent-soft p-2">
              <Icon className="h-4 w-4 text-accent" aria-hidden />
            </span>
            <CardTitle className="truncate text-base">{module.label}</CardTitle>
          </div>
          <Badge variant="outline">
            <Clock className="h-2.5 w-2.5" aria-hidden />
            Step {module.phase} of 10
          </Badge>
        </CardHeader>

        <CardContent className="space-y-4">
          <p className="text-sm leading-relaxed text-content-muted">{module.summary}</p>

          <div className="rounded-md border border-line bg-surface-raised/50 px-4 py-3">
            <p className="text-sm font-medium text-content">Not built yet</p>
            <p className="mt-1 text-xs leading-relaxed text-content-muted">
              This area is empty on purpose. Nothing is connected to it yet, so showing
              prices, signals or charts here would mean inventing them — and invented
              numbers are worse than none when real money follows.
            </p>
            <div className="mt-3">
              <Progress value={module.phase - 1} max={10} label="Steps built before this one" />
            </div>
          </div>

          {capabilities && capabilities.length > 0 ? (
            <div>
              <div className="mb-2 flex items-center gap-1.5">
                <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden />
                <h3 className="text-xs font-semibold text-content">
                  What you will be able to do here
                </h3>
              </div>
              <ul className="grid gap-2 sm:grid-cols-2">
                {capabilities.map((item) => (
                  <li
                    key={item}
                    className="rounded-md border border-line bg-surface px-3 py-2 text-xs leading-relaxed text-content-muted"
                  >
                    {item}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  )
}
