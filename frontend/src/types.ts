export interface Flag {
  flag_id: string
  vehicle_id: string
  status: 'pending' | 'confirmed' | 'dismissed' | 'rescanned'
  created_at: string | null
  resolved_at: string | null
  admin_id: string | null
  admin_note: string | null
  condition_score: number | null   // 1–10, 10 = perfect
  damage_summary: string | null
  damage_classes: string[]
  estimated_repair_cost: string | null
  confidence: number | null        // 0.0–1.0
  flag_reason: string | null
  annotated_image_url: string | null
}

export interface Stats {
  total: number
  pending: number
  confirmed: number
  dismissed: number
  rescanned: number
}

export interface AdminActionPayload {
  flag_id: string
  action: 'confirm' | 'dismiss' | 'rescan' | 'note'
  admin_id: string
  note?: string | null
}

export type StatusFilter = 'all' | 'pending' | 'confirmed' | 'dismissed' | 'rescanned'

export interface Toast {
  id: string
  flag: Flag
}

export interface Report {
  report_id: string
  frame_id: string
  vehicle_id: string
  condition_score: number | null
  damage_summary: string | null
  damage_classes: string[]
  estimated_repair_cost: string | null
  confidence: number | null
  annotated_image_url: string | null
  created_at: string | null
}
