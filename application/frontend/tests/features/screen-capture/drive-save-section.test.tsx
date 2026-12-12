import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DriveSaveSection } from '@/features/screen-capture/components/DriveSaveSection'
import type { DriveClient } from '@/features/screen-capture/drive/drive-client'
import type { CapturedImage } from '@/features/screen-capture/types'

const images: CapturedImage[] = [1, 2].map((id) => ({
  id,
  blob: new Blob([String(id)], { type: 'image/png' }),
  url: `blob:${id}`,
  thumbnail: { width: 1, height: 1, data: new Uint8Array(1) },
}))

function fakeClient(overrides: Partial<DriveClient> = {}): DriveClient {
  return {
    account: 'me@example.com',
    prepare: vi.fn(async () => {}),
    pickFolder: vi.fn(async () => ({ id: 'parent', name: '資料' })),
    saveFiles: vi.fn(async () => 'https://drive.google.com/new-folder'),
    ...overrides,
  }
}

const chooseButton = () => screen.getByRole('button', { name: '保存先フォルダを選ぶ' })
const saveButton = () => screen.getByRole('button', { name: 'Drive に保存' })

describe('Drive への保存', () => {
  beforeEach(() => localStorage.clear())

  it('選んだフォルダに、入力した名前のフォルダで保存する', async () => {
    const client = fakeClient()
    render(<DriveSaveSection client={client} images={images} />)
    expect(saveButton()).toBeDisabled()

    await userEvent.click(chooseButton())
    await userEvent.type(screen.getByLabelText('新しいフォルダ名'), '  会議資料 ')
    await userEvent.click(saveButton())

    expect(client.saveFiles).toHaveBeenCalledWith(
      'parent',
      '会議資料',
      [
        { name: 'slide-001.png', blob: images[0]?.blob },
        { name: 'slide-002.png', blob: images[1]?.blob },
      ],
      expect.any(Function),
    )
    expect(screen.getByRole('link', { name: '保存したフォルダを開く' })).toHaveAttribute(
      'href',
      'https://drive.google.com/new-folder',
    )
  })

  it('フォルダ名が空欄なら、日時の名前にする', async () => {
    const client = fakeClient()
    render(<DriveSaveSection client={client} images={images} />)

    await userEvent.click(chooseButton())
    await userEvent.click(saveButton())

    expect(vi.mocked(client.saveFiles).mock.calls[0]?.[1]).toMatch(/^capture-\d{8}-\d{6}$/)
  })

  it('選んだフォルダをアカウントごとに覚える', async () => {
    const first = render(<DriveSaveSection client={fakeClient()} images={images} />)
    await userEvent.click(chooseButton())
    first.unmount()

    const second = render(<DriveSaveSection client={fakeClient()} images={images} />)
    expect(screen.getByText('保存先：資料')).toBeInTheDocument()
    second.unmount()

    render(
      <DriveSaveSection client={fakeClient({ account: 'other@example.com' })} images={images} />,
    )
    expect(screen.getByText('保存先：未選択')).toBeInTheDocument()
  })

  it('途中で失敗したら、保存できた枚数と理由を表示する', async () => {
    const client = fakeClient({
      saveFiles: vi.fn(async (_parent, _name, _files, onProgress) => {
        onProgress(1)
        throw new Error('通信に失敗しました')
      }),
    })
    render(<DriveSaveSection client={client} images={images} />)

    await userEvent.click(chooseButton())
    await userEvent.click(saveButton())

    expect(screen.getByRole('alert')).toHaveTextContent('通信に失敗しました')
    expect(screen.getByRole('status')).toHaveTextContent('2枚中1枚を保存した時点で中断')
    expect(saveButton()).toBeEnabled()
  })
})
