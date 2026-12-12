import type { DriveClient } from './drive-client'

/** 開発用。Google に接続せず、保存できたことにする。 */
export function createMockDriveClient(email: string): DriveClient {
  return {
    account: email,
    async prepare() {},
    async pickFolder() {
      return { id: 'mock-folder', name: 'モックのフォルダ' }
    },
    async saveFiles(_parentId, _folderName, files, onProgress) {
      files.forEach((_, index) => onProgress(index + 1))
      return 'https://drive.google.com/drive/my-drive'
    },
  }
}
