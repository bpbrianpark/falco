type WsStatus = 'connecting' | 'connected' | 'disconnected'

interface TopNavProps {
  wsStatus: WsStatus
}

const WS_LABELS: Record<WsStatus, string> = {
  connecting:   'CONNECTING',
  connected:    'LIVE',
  disconnected: 'OFFLINE',
}

export function TopNav({ wsStatus }: TopNavProps) {
  return (
    <nav className="topnav">
      <div className="topnav__brand">
        <div className="topnav__logo">
          <svg width="22" height="24" viewBox="0 0 306 326" fill="none" aria-hidden>
            <path d="M156 26L285.904 251H26.0962L156 26Z" fill="#4B90FF"/>
            <path d="M137.354 165.904L25.6365 251.404L155.54 26.4038L137.354 165.904Z" fill="#2a2a2a"/>
            <path d="M285.74 251H176.001L222.978 215.047L230.633 156.322L230.855 155.938L285.74 251Z" fill="#9EAE39"/>
            <path d="M156 156.383L188.28 100L192.934 134.712L220.854 155.919L220.985 156.147L156 156.383Z" fill="#A7271B"/>
          </svg>
        </div>
        <div className="topnav__name">
          <span className="topnav__system">FALCO</span>
          <span className="topnav__subtitle">Fleet Automated Lot Condition Observer</span>
        </div>
      </div>

      <div className="topnav__right">
        <div className={`ws-status ws-status--${wsStatus}`}>
          <div className="ws-status__dot" aria-hidden />
          <span className="ws-status__label">{WS_LABELS[wsStatus]}</span>
        </div>
      </div>
    </nav>
  )
}
