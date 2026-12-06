import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'
import { EmptyState } from '@/components/states/empty-state'

export default function NotFound() {
  return (
    <EmptyState
      icon={Compass}
      title="Page not found"
      description="That route does not exist in SwingPilot AI."
      footer={
        <Link to="/" className="text-2xs text-accent hover:underline">
          Return to Overview
        </Link>
      }
    />
  )
}
