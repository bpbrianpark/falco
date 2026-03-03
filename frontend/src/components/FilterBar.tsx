import type { Stats, StatusFilter } from '../types'

interface FilterBarProps {
  current: StatusFilter
  onChange: (f: StatusFilter) => void
  counts: Stats
}

const TABS: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all',        label: 'All' },
  { value: 'pending',    label: 'Pending' },
  { value: 'confirmed',  label: 'Confirmed' },
  { value: 'dismissed',  label: 'Dismissed' },
  { value: 'rescanned',  label: 'Rescanned' },
]

function getCount(filter: StatusFilter, counts: Stats): number {
  if (filter === 'all')       return counts.total
  if (filter === 'pending')   return counts.pending
  if (filter === 'confirmed') return counts.confirmed
  if (filter === 'dismissed') return counts.dismissed
  if (filter === 'rescanned') return counts.rescanned
  return 0
}

export function FilterBar({ current, onChange, counts }: FilterBarProps) {
  return (
    <div className="filter-bar" role="tablist" aria-label="Filter flags by status">
      {TABS.map(({ value, label }) => (
        <button
          key={value}
          role="tab"
          aria-selected={current === value}
          className={`filter-tab${current === value ? ' filter-tab--active' : ''}`}
          onClick={() => onChange(value)}
        >
          {label}
          <span className="filter-tab__count">{getCount(value, counts)}</span>
        </button>
      ))}
    </div>
  )
}
