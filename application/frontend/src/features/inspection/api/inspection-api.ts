import type { HttpClient } from '@/api'
import type { InspectionResult } from '../types'

export function runInspection(client: HttpClient): Promise<InspectionResult> {
  return client.post('/api/v1/inspections')
}
