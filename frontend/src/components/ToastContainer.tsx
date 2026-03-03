import { useEffect } from 'react'
import type { Toast } from '../types'

interface ToastContainerProps {
  toasts: Toast[]
  onDismiss: (id: string) => void
}

interface ToastItemProps {
  toast: Toast
  onDismiss: (id: string) => void
}

function ToastItem({ toast, onDismiss }: ToastItemProps) {
  const { flag } = toast

  useEffect(() => {
    const timer = setTimeout(() => onDismiss(toast.id), 6000)
    return () => clearTimeout(timer)
  }, [toast.id, onDismiss])

  // Values must match CSS tokens: --text-tertiary, --green, --amber, --red
  const scoreColor =
    flag.condition_score === null     ? '#9E968D'
    : flag.condition_score >= 7       ? '#267A4A'
    : flag.condition_score >= 4       ? '#C17D1A'
                                      : '#B8341B'

  const confPct = flag.confidence !== null
    ? `${Math.round(flag.confidence * 100)}%`
    : '?%'

  return (
    <div className="toast" role="alert" aria-live="polite">
      <div className="toast__stripe" style={{ background: scoreColor }} />
      <div className="toast__content">
        <div className="toast__header">
          <span className="toast__alert">New Flag</span>
          <span className="toast__vid">{flag.vehicle_id}</span>
        </div>
        <div className="toast__summary">
          {flag.damage_summary ?? 'Damage detected — review required'}
        </div>
        <div className="toast__meta">
          <span>Score {flag.condition_score ?? '?'}/10</span>
          <span className="toast__dot">·</span>
          <span>Conf {confPct}</span>
        </div>
      </div>
      <button
        className="toast__close"
        onClick={() => onDismiss(toast.id)}
        aria-label="Dismiss notification"
      >
        ✕
      </button>
    </div>
  )
}

export function ToastContainer({ toasts, onDismiss }: ToastContainerProps) {
  if (toasts.length === 0) return null
  return (
    <div className="toast-container">
      {toasts.map((t) => (
        <ToastItem key={t.id} toast={t} onDismiss={onDismiss} />
      ))}
    </div>
  )
}
