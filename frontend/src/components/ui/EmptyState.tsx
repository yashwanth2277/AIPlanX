import type { ReactNode } from 'react'
import { Inbox, type LucideIcon } from 'lucide-react'
import { EmptyStateArtwork, type EmptyIllustration } from './AmbientArtwork'

export function EmptyState({
  icon: Icon = Inbox,
  illustration,
  title,
  message,
  action,
}: {
  icon?: LucideIcon
  illustration?: EmptyIllustration
  title: string
  message: string
  action?: ReactNode
}) {
  return (
    <div className="ax-empty">
      {illustration && <EmptyStateArtwork variant={illustration} />}
      <Icon aria-hidden size={22} />
      <h2>{title}</h2>
      <p>{message}</p>
      {action}
    </div>
  )
}
