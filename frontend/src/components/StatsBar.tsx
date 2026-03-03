import type { Stats } from '../types'

interface StatsBarProps {
  stats: Stats
}

interface StatCardProps {
  label: string
  value: number
  variant: 'default' | 'pending' | 'confirmed' | 'dismissed'
}

function StatCard({ label, value, variant }: StatCardProps) {
  return (
    <div className={`stat-card stat-card--${variant}`}>
      <div className="stat-card__label">{label}</div>
      <div className="stat-card__value">{value}</div>
    </div>
  )
}

export function StatsBar({ stats }: StatsBarProps) {
  return (
    <div className="stats-bar">
      <StatCard label="Total Flags"    value={stats.total}     variant="default"   />
      <StatCard label="Pending Review" value={stats.pending}   variant="pending"   />
      <StatCard label="Confirmed"      value={stats.confirmed} variant="confirmed" />
      <StatCard label="Dismissed"      value={stats.dismissed} variant="dismissed" />
    </div>
  )
}
