import type { Report } from '../types'
import { formatRelativeTime } from '../utils'

interface InspectionCardProps {
  report: Report
  onDelete: (reportId: string) => void
}

export function InspectionCard({ report, onDelete }: InspectionCardProps) {
  const imageUrl = report.annotated_image_url
    ? report.annotated_image_url.startsWith('http')
      ? report.annotated_image_url
      : `http://localhost:8000${report.annotated_image_url}`
    : null

  const score = report.condition_score

  const scoreColor =
    score === null ? 'var(--text-lo)'
    : score >= 7   ? 'var(--green)'
    : score >= 4   ? 'var(--amber)'
                   : 'var(--red)'

  return (
    <article className="inspection-card">

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="inspection-card__header">
        <span className="flag-card__vid">{report.vehicle_id}</span>
        <span className="status-badge status-badge--passed">PASSED</span>
        <span className="flex-spacer" />
        <span className="flag-card__fid">{report.report_id}</span>
        <time className="flag-card__time">
          {report.created_at ? formatRelativeTime(report.created_at) : '—'}
        </time>
      </header>

      {/* ── Body ───────────────────────────────────────────────────────── */}
      <div className="flag-card__body">

        {/* Left: annotated image */}
        <div className="flag-card__image-pane">
          {imageUrl ? (
            <img
              src={imageUrl}
              alt={`Inspection photo — ${report.vehicle_id}`}
              loading="lazy"
            />
          ) : (
            <div className="flag-card__no-image">
              <span>NO IMAGE</span>
              <span className="flag-card__no-image-sub">awaiting processing</span>
            </div>
          )}
        </div>

        {/* Right: read-only assessment */}
        <div className="flag-card__assessment">

          <div className="assess-block">
            <div className="assess-label">Condition Score</div>
            <div className="inspection-card__score" style={{ color: scoreColor }}>
              {score !== null ? `${score} / 10` : '—'}
            </div>
          </div>

          <div className="assess-block">
            <div className="assess-label">Summary</div>
            <div className="assess-value">
              {report.damage_summary ?? <span className="assess-muted">—</span>}
            </div>
          </div>

          {report.damage_classes.length > 0 && (
            <div className="assess-block">
              <div className="assess-label">Detected Classes</div>
              <div className="damage-chips">
                {report.damage_classes.map((c) => (
                  <span key={c} className="damage-chip">{c}</span>
                ))}
              </div>
            </div>
          )}

          <div className="assess-grid">
            <div className="assess-block">
              <div className="assess-label">Est. Repair</div>
              <div className="assess-value assess-value--mono">
                {report.estimated_repair_cost ?? 'N/A'}
              </div>
            </div>
            <div className="assess-block">
              <div className="assess-label">AI Confidence</div>
              <div className="assess-value assess-value--mono">
                {report.confidence !== null ? `${Math.round(report.confidence * 100)}%` : '—'}
              </div>
            </div>
          </div>

        </div>
      </div>

      <footer className="flag-card__actions">
        <button
          className="action-btn action-btn--delete"
          onClick={() => onDelete(report.report_id)}
          title="Delete this inspection"
        >
          ✕ Delete
        </button>
      </footer>

    </article>
  )
}
