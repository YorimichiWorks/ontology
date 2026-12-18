import { createContext } from 'react'
import type { ResultStore } from './result-store'

export interface TranscriptionPersistence {
  resultStore: ResultStore | null
  setPersistence: (enabled: boolean) => void
  cleanupFailed: boolean
}

export const TranscriptionPersistenceContext = createContext<TranscriptionPersistence | null>(null)
