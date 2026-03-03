import { useCallback, useEffect, useRef, useState } from 'react'
import { deleteFlag, deleteReport, fetchFlags, fetchReports, postAdminAction } from './api'
import { FilterBar } from './components/FilterBar'
import { FlagCard } from './components/FlagCard'
import { InspectionCard } from './components/InspectionCard'
import { StatsBar } from './components/StatsBar'
import { ToastContainer } from './components/ToastContainer'
import { TopNav } from './components/TopNav'
import type { AdminActionPayload, Flag, Report, Stats, StatusFilter, Toast } from './types'

type WsStatus = 'connecting' | 'connected' | 'disconnected'
type View = 'flags' | 'inspections'

export default function App() {
  const [flags,      setFlags]      = useState<Flag[]>([])
  const [stats,      setStats]      = useState<Stats>({ total: 0, pending: 0, confirmed: 0, dismissed: 0, rescanned: 0 })
  const [filter,     setFilter]     = useState<StatusFilter>('all')
  const [wsStatus,   setWsStatus]   = useState<WsStatus>('connecting')
  const [toasts,     setToasts]     = useState<Toast[]>([])
  const [loading,    setLoading]    = useState(true)
  const [error,      setError]      = useState<string | null>(null)
  const [newFlagIds, setNewFlagIds] = useState<Set<string>>(new Set())
  const [view,           setView]           = useState<View>('flags')
  const [reports,        setReports]        = useState<Report[]>([])
  const [reportsLoading, setReportsLoading] = useState(false)
  const [reportsLoaded,  setReportsLoaded]  = useState(false)

  const wsRef        = useRef<WebSocket | null>(null)
  const reconnectRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // ── Request notification permission on mount ─────────────────────────────
  useEffect(() => {
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission()
    }
  }, [])

  // ── Initial data fetch ───────────────────────────────────────────────────
  useEffect(() => {
    fetchFlags()
      .then(({ flags: f, stats: s }) => { setFlags(f); setStats(s) })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  // ── WebSocket ────────────────────────────────────────────────────────────
  const connectWS = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/flags`)
    wsRef.current = ws

    ws.onopen = () => {
      setWsStatus('connected')
      if (reconnectRef.current) { clearTimeout(reconnectRef.current); reconnectRef.current = null }
    }

    ws.onclose = () => {
      setWsStatus('disconnected')
      reconnectRef.current = setTimeout(connectWS, 3000)
    }

    ws.onerror = () => setWsStatus('disconnected')

    ws.onmessage = (e: MessageEvent) => {
      try {
        const newFlag = JSON.parse(e.data as string) as Flag

        // Populate fields the backend WS payload omits (new flags are always pending)
        if (!newFlag.status)         newFlag.status = 'pending'
        if (!newFlag.damage_classes) newFlag.damage_classes = []
        if (!newFlag.created_at)     newFlag.created_at = new Date().toISOString()

        setFlags((prev) => [newFlag, ...prev])
        setStats((prev) => ({ ...prev, total: prev.total + 1, pending: prev.pending + 1 }))

        // Mark as new (drives card entry animation)
        setNewFlagIds((prev) => new Set([...prev, newFlag.flag_id]))
        setTimeout(() => {
          setNewFlagIds((prev) => { const n = new Set(prev); n.delete(newFlag.flag_id); return n })
        }, 2500)

        setToasts((prev) => [
          ...prev,
          { id: `${newFlag.flag_id}-${Date.now()}`, flag: newFlag },
        ])

        if (Notification.permission === 'granted') {
          new Notification(`FALCO — Flag: ${newFlag.vehicle_id}`, {
            body: newFlag.damage_summary ?? 'Damage detected — review required',
            silent: false,
          })
        }
      } catch {
        // Ignore non-JSON keep-alive pings echoed back
      }
    }

    // Keep-alive ping
    const ping = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send('ping')
    }, 25_000)

    return () => clearInterval(ping)
  }, [])

  useEffect(() => {
    const cleanup = connectWS()
    return () => {
      cleanup?.()
      if (reconnectRef.current) { clearTimeout(reconnectRef.current); reconnectRef.current = null }
      if (wsRef.current) {
        wsRef.current.onclose   = null
        wsRef.current.onerror   = null
        wsRef.current.onmessage = null
        wsRef.current.close()
        wsRef.current = null
      }
    }
  }, [connectWS])

  // ── Admin action ─────────────────────────────────────────────────────────
  const handleAction = useCallback(async (
    flagId: string,
    action: AdminActionPayload['action'],
    note?: string,
  ) => {
    const result = await postAdminAction({ flag_id: flagId, action, admin_id: 'admin_001', note })

    setFlags((prev) =>
      prev.map((f) =>
        f.flag_id !== flagId ? f : {
          ...f,
          status:       result.status as Flag['status'],
          admin_note:   action === 'note' ? (note ?? f.admin_note) : f.admin_note,
          resolved_at:  ['confirm', 'dismiss', 'rescan'].includes(action)
                          ? new Date().toISOString()
                          : f.resolved_at,
        },
      ),
    )

    setStats((prev) => {
      if (action === 'confirm') return { ...prev, pending: prev.pending - 1, confirmed: prev.confirmed + 1 }
      if (action === 'dismiss') return { ...prev, pending: prev.pending - 1, dismissed: prev.dismissed + 1 }
      if (action === 'rescan')  return { ...prev, pending: prev.pending - 1, rescanned: prev.rescanned + 1 }
      return prev
    })
  }, [])

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  // ── Delete handlers ───────────────────────────────────────────────────────
  const handleDeleteFlag = useCallback(async (flagId: string) => {
    await deleteFlag(flagId)
    setFlags((prev) => prev.filter((f) => f.flag_id !== flagId))
    fetchFlags().then(({ stats: s }) => setStats(s)).catch(() => {})
  }, [])

  const handleDeleteReport = useCallback(async (reportId: string) => {
    await deleteReport(reportId)
    setReports((prev) => prev.filter((r) => r.report_id !== reportId))
  }, [])

  // ── Lazy-load passed inspections on first switch to that view ────────────
  const handleViewChange = useCallback((next: View) => {
    setView(next)
    if (next === 'inspections' && !reportsLoaded) {
      setReportsLoading(true)
      fetchReports()
        .then(({ reports: r }) => { setReports(r); setReportsLoaded(true) })
        .finally(() => setReportsLoading(false))
    }
  }, [reportsLoaded])

  // ── Filtered view ────────────────────────────────────────────────────────
  const filteredFlags = filter === 'all'
    ? flags
    : flags.filter((f) => f.status === filter)

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div className="app">
      <TopNav wsStatus={wsStatus} />

      <main className="app__main">
        <StatsBar stats={stats} />

        {/* ── View toggle ──────────────────────────────────────────────── */}
        <div className="view-toggle">
          <button
            className={`view-toggle__btn${view === 'flags' ? ' view-toggle__btn--active' : ''}`}
            onClick={() => handleViewChange('flags')}
          >
            Flags
            {stats.pending > 0 && (
              <span className="view-toggle__badge">{stats.pending}</span>
            )}
          </button>
          <button
            className={`view-toggle__btn${view === 'inspections' ? ' view-toggle__btn--active' : ''}`}
            onClick={() => handleViewChange('inspections')}
          >
            Passed Inspections
          </button>
        </div>

        {/* ── Flags view ───────────────────────────────────────────────── */}
        {view === 'flags' && (
          <>
            <FilterBar current={filter} onChange={setFilter} counts={stats} />

            {loading && (
              <div className="app__loading">
                <div className="loading-spinner" />
                <span>Loading inspection data…</span>
              </div>
            )}

            {error && (
              <div className="app__error">
                <strong>Backend unreachable:</strong> {error} — is the server running?
              </div>
            )}

            {!loading && !error && (
              <div className="flags-list" role="list">
                {filteredFlags.length === 0 ? (
                  <div className="empty-state">
                    <div className="empty-state__icon">✓</div>
                    <div className="empty-state__title">
                      {filter === 'all' ? 'No flags yet' : `No ${filter} flags`}
                    </div>
                    <div className="empty-state__sub">
                      {filter === 'all'
                        ? 'Start an inspection — run robot_simulator.py to see results here'
                        : 'Try a different filter above'}
                    </div>
                  </div>
                ) : (
                  filteredFlags.map((flag) => (
                    <FlagCard
                      key={flag.flag_id}
                      flag={flag}
                      isNew={newFlagIds.has(flag.flag_id)}
                      onAction={handleAction}
                      onDelete={handleDeleteFlag}
                    />
                  ))
                )}
              </div>
            )}
          </>
        )}

        {/* ── Passed inspections view ──────────────────────────────────── */}
        {view === 'inspections' && (
          <>
            {reportsLoading && (
              <div className="app__loading">
                <div className="loading-spinner" />
                <span>Loading inspections…</span>
              </div>
            )}

            {!reportsLoading && (
              <div className="flags-list" role="list">
                {reports.length === 0 ? (
                  <div className="empty-state">
                    <div className="empty-state__icon">✓</div>
                    <div className="empty-state__title">No passed inspections yet</div>
                    <div className="empty-state__sub">
                      Vehicles that clear all thresholds will appear here
                    </div>
                  </div>
                ) : (
                  reports.map((report) => (
                    <InspectionCard key={report.report_id} report={report} onDelete={handleDeleteReport} />
                  ))
                )}
              </div>
            )}
          </>
        )}
      </main>

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  )
}
