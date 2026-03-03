import type { AdminActionPayload, Flag, Report, Stats } from './types'

export async function fetchFlags(): Promise<{ flags: Flag[]; stats: Stats }> {
  const res = await fetch('/api/flags')
  if (!res.ok) throw new Error(`Failed to load flags (${res.status})`)
  return res.json()
}

export async function fetchReports(): Promise<{ reports: Report[] }> {
  const res = await fetch('/api/reports')
  if (!res.ok) throw new Error(`Failed to load reports (${res.status})`)
  return res.json()
}

export async function postAdminAction(
  payload: AdminActionPayload,
): Promise<{ flag_id: string; status: string }> {
  const res = await fetch('/admin/action', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!res.ok) throw new Error(`Action failed (${res.status})`)
  return res.json()
}

export async function deleteFlag(flagId: string): Promise<void> {
  const res = await fetch(`/api/flags/${flagId}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`Delete failed (${res.status})`)
}

export async function deleteReport(reportId: string): Promise<void> {
  const res = await fetch(`/api/reports/${reportId}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`Delete failed (${res.status})`)
}
