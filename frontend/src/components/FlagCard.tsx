import { useCallback, useEffect, useRef, useState } from 'react'
import type { AdminActionPayload, Flag } from '../types'
import { formatRelativeTime } from '../utils'

interface FlagCardProps {
  flag: Flag
  isNew?: boolean
  onAction: (flagId: string, action: AdminActionPayload['action'], note?: string) => Promise<void>
  onDelete: (flagId: string) => void
}

function ScoreSegments({ score }: { score: number | null }) {
  const color =
    score === null  ? 'var(--text-lo)'
    : score >= 7    ? 'var(--green)'
    : score >= 4    ? 'var(--amber)'
                    : 'var(--red)'

  return (
    <div className="score-segments">
      {Array.from({ length: 10 }, (_, i) => {
        const active = score !== null && i < score
        return (
          <div
            key={i}
            className={`score-seg${active ? ' score-seg--active' : ''}`}
            style={active ? { background: color, boxShadow: `0 0 5px ${color}55` } : {}}
          />
        )
      })}
      <span className="score-num" style={{ color }}>
        {score !== null ? `${score}/10` : '—'}
      </span>
    </div>
  )
}

export function FlagCard({ flag, isNew = false, onAction, onDelete }: FlagCardProps) {
  const [noteOpen, setNoteOpen]   = useState(false)
  const [noteText, setNoteText]   = useState(flag.admin_note ?? '')
  const [acting,   setActing]     = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (noteOpen) inputRef.current?.focus()
  }, [noteOpen])

  const resolved = ['confirmed', 'dismissed', 'rescanned'].includes(flag.status)

  // Annotated images are relative paths served by FastAPI
  const imageUrl = flag.annotated_image_url
    ? flag.annotated_image_url.startsWith('http')
      ? flag.annotated_image_url
      : `http://localhost:8000${flag.annotated_image_url}`
    : null

  const act = useCallback(
    async (action: AdminActionPayload['action']) => {
      setActing(true)
      try { await onAction(flag.flag_id, action) }
      finally { setActing(false) }
    },
    [flag.flag_id, onAction],
  )

  const submitNote = useCallback(async () => {
    const trimmed = noteText.trim()
    if (!trimmed) return
    setActing(true)
    try {
      await onAction(flag.flag_id, 'note', trimmed)
      setNoteOpen(false)
    } finally {
      setActing(false)
    }
  }, [flag.flag_id, noteText, onAction])

  const classes = [
    'flag-card',
    isNew     && 'flag-card--new',
    resolved  && 'flag-card--resolved',
  ].filter(Boolean).join(' ')

  return (
    <article className={classes}>

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <header className="flag-card__header">
        <span className="flag-card__vid">{flag.vehicle_id}</span>
        <span className={`status-badge status-badge--${flag.status}`}>
          {flag.status.toUpperCase()}
        </span>
        <span className="flex-spacer" />
        <span className="flag-card__fid">{flag.flag_id}</span>
        <time className="flag-card__time">
          {flag.created_at ? formatRelativeTime(flag.created_at) : '—'}
        </time>
      </header>

      {/* ── Body ───────────────────────────────────────────────────────── */}
      <div className="flag-card__body">

        {/* Left: annotated image */}
        <div className="flag-card__image-pane">
          {imageUrl ? (
            <img
              src={imageUrl}
              alt={`Annotated damage — ${flag.vehicle_id}`}
              loading="lazy"
            />
          ) : (
            <div className="flag-card__no-image">
              <span>NO IMAGE</span>
              <span className="flag-card__no-image-sub">awaiting processing</span>
            </div>
          )}
        </div>

        {/* Right: AI assessment */}
        <div className="flag-card__assessment">

          {/* Condition score */}
          <div className="assess-block">
            <div className="assess-label">Condition Score</div>
            <ScoreSegments score={flag.condition_score} />
          </div>

          {/* Damage summary */}
          <div className="assess-block">
            <div className="assess-label">Damage Summary</div>
            <div className="assess-value">
              {flag.damage_summary ?? <span className="assess-muted">—</span>}
            </div>
          </div>

          {/* Detected classes */}
          <div className="assess-block">
            <div className="assess-label">Detected Classes</div>
            <div className="damage-chips">
              {flag.damage_classes.length > 0
                ? flag.damage_classes.map((c) => (
                    <span key={c} className="damage-chip">{c}</span>
                  ))
                : <span className="assess-muted">none</span>
              }
            </div>
          </div>

          {/* Cost + Confidence */}
          <div className="assess-grid">
            <div className="assess-block">
              <div className="assess-label">Est. Repair</div>
              <div className="assess-value assess-value--mono">
                {flag.estimated_repair_cost ?? 'N/A'}
              </div>
            </div>
            <div className="assess-block">
              <div className="assess-label">AI Confidence</div>
              <div className="assess-value assess-value--mono">
                {flag.confidence !== null ? `${Math.round(flag.confidence * 100)}%` : '—'}
              </div>
            </div>
          </div>

          {/* Flag reason */}
          {flag.flag_reason && (
            <div className="assess-block">
              <div className="assess-label">Flag Reason</div>
              <div className="assess-value assess-value--amber">{flag.flag_reason}</div>
            </div>
          )}

          {/* Admin note (read-only display) */}
          {flag.admin_note && !noteOpen && (
            <div className="assess-block">
              <div className="assess-label">Admin Note</div>
              <div className="assess-value assess-value--note">{flag.admin_note}</div>
            </div>
          )}

        </div>
      </div>

      {/* ── Inline note input ───────────────────────────────────────────── */}
      {noteOpen && (
        <div className="flag-card__note-row">
          <input
            ref={inputRef}
            className="note-input"
            type="text"
            value={noteText}
            onChange={(e) => setNoteText(e.target.value)}
            placeholder="Enter note..."
            onKeyDown={(e) => {
              if (e.key === 'Enter')  submitNote()
              if (e.key === 'Escape') setNoteOpen(false)
            }}
          />
          <button
            className="action-btn action-btn--save"
            onClick={submitNote}
            disabled={!noteText.trim() || acting}
          >
            Save
          </button>
          <button
            className="action-btn action-btn--cancel"
            onClick={() => setNoteOpen(false)}
          >
            Cancel
          </button>
        </div>
      )}

      {/* ── Action bar ─────────────────────────────────────────────────── */}
      <footer className={`flag-card__actions${resolved ? ' flag-card__actions--resolved' : ''}`}>
        <button
          className="action-btn action-btn--confirm"
          onClick={() => act('confirm')}
          disabled={resolved || acting}
        >
          ✓ Pass Inspection
        </button>
        <button
          className="action-btn action-btn--dismiss"
          onClick={() => act('dismiss')}
          disabled={resolved || acting}
        >
          ✗ Dismiss
        </button>
        <button
          className="action-btn action-btn--rescan"
          onClick={() => act('rescan')}
          disabled={resolved || acting}
        >
          ↺ Re-inspect
        </button>
        <button
          className="action-btn action-btn--note"
          onClick={() => setNoteOpen((o) => !o)}
          disabled={acting}
        >
          ✏ Note
        </button>

        {resolved && (
          <span className="flag-card__resolved-label">
            {flag.status.toUpperCase()}
            {flag.resolved_at ? ` · ${formatRelativeTime(flag.resolved_at)}` : ''}
          </span>
        )}

        <button
          className="action-btn action-btn--delete"
          onClick={() => onDelete(flag.flag_id)}
          disabled={acting}
          title="Delete this inspection"
        >
          ✕ Delete
        </button>
      </footer>

    </article>
  )
}
