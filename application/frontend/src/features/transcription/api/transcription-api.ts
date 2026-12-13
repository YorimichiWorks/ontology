import type { HttpClient } from '@/api'
import type { PageInput, TranscriptFormat } from '../types'

export interface FormattedTranscript {
  text: string
  failed_pages: number[]
}

export function transcribeImage(client: HttpClient, file: File): Promise<{ text: string }> {
  const form = new FormData()
  form.append('image', file, file.name)
  return client.postForm('/api/v1/transcriptions', form)
}

export function formatTranscript(
  client: HttpClient,
  pages: readonly PageInput[],
  format: TranscriptFormat,
): Promise<FormattedTranscript> {
  return client.post('/api/v1/transcripts/format', { pages, format })
}
