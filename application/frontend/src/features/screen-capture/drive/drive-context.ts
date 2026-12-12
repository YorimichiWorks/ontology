import { createContext, useContext } from 'react'
import type { DriveClient } from './drive-client'

/** null なら Drive への保存を使わない(設定がない場合)。 */
export const DriveClientContext = createContext<DriveClient | null>(null)

export function useDriveClient(): DriveClient | null {
  return useContext(DriveClientContext)
}
