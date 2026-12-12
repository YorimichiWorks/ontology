import type { HttpClient } from '@/api'
import type { PageInput, TranscriptFormat } from '../types'

export interface TranscriptSection {
  /** 最初の見出しより前の本文では null。 */
  heading: string | null
  body: string
}

export interface FormattedTranscript {
  text: string
  sections: TranscriptSection[]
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
