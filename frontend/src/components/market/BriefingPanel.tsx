import { FileText } from 'lucide-react'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import type { BriefingInfo } from '@/types/market'

export function BriefingPanel({ briefing }: { briefing: BriefingInfo }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Daily briefing</CardTitle>
        </div>
        {briefing.as_of ? (
          <span className="text-2xs text-content-faint">session {briefing.as_of}</span>
        ) : null}
      </CardHeader>

      <CardContent className="space-y-4">
        <p className="rounded-md bg-accent-soft px-3 py-2.5 text-sm font-medium text-accent-deep">
          {briefing.headline}
        </p>

        <div className="grid gap-4 sm:grid-cols-2">
          {briefing.sections.map((section) => (
            <section key={section.title}>
              <h3 className="label-eyebrow mb-1.5">{section.title}</h3>
              <ul className="space-y-1">
                {section.lines.map((line) => (
                  <li key={line} className="text-xs leading-relaxed text-content-muted">
                    {line}
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </CardContent>

      <CardFooter>{briefing.disclaimer}</CardFooter>
    </Card>
  )
}
