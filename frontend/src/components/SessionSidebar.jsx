import { useEffect, useState } from 'react'
import { listSessions } from '../api'

export default function SessionSidebar({ currentSessionId, onSelectSession }) {
  const [sessions, setSessions] = useState([])
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (open) listSessions().then(setSessions).catch(() => {})
  }, [open])

  return (
    <div className="session-sidebar">
      <button onClick={() => setOpen(o => !o)}>
        {open ? '✕ Close' : 'Session History'}
      </button>
      {open && (
        <ul className="session-list">
          {sessions.length === 0 && <li>No sessions yet.</li>}
          {sessions.map(s => (
            <li
              key={s.session_id}
              className={s.session_id === currentSessionId ? 'active' : ''}
              onClick={() => { onSelectSession(s.session_id); setOpen(false) }}
            >
              {new Date(s.created_at).toLocaleString()}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
