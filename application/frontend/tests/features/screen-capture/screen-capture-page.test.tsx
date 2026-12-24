import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ScreenCapturePage } from '@/features/screen-capture'
import type * as Zip from '@/features/screen-capture/zip'
import { createFakeSession, createFakeTicker, solid } from './helpers'

const mocks = vi.hoisted(() => ({
  supported: true,
  startDisplayCapture: vi.fn(),
  startTicker: vi.fn(),
  startTabCapture: vi.fn(),
  createZip: vi.fn(),
  downloadBlob: vi.fn(),
  sound: { capture: vi.fn(), finish: vi.fn(), close: vi.fn() },
  createCaptureSound: vi.fn(),
}))

vi.mock('@/features/screen-capture/capture-session', () => ({
  isScreenCaptureSupported: () => mocks.supported,
  startDisplayCapture: mocks.startDisplayCapture,
}))
vi.mock('@/features/screen-capture/tab-capture', () => ({
  startTabCapture: mocks.startTabCapture,
}))
vi.mock('@/features/screen-capture/sound', () => ({
  createCaptureSound: mocks.createCaptureSound,
}))
vi.mock('@/features/screen-capture/ticker', () => ({ startTicker: mocks.startTicker }))
vi.mock('@/features/screen-capture/zip', async (importOriginal) => ({
  ...(await importOriginal<typeof Zip>()),
  createZip: mocks.createZip,
}))
vi.mock('@/features/screen-capture/download', () => ({ downloadBlob: mocks.downloadBlob }))

function setup() {
  const session = createFakeSession()
  const ticker = createFakeTicker()
  mocks.startDisplayCapture.mockResolvedValue(session)
  mocks.startTicker.mockImplementation(ticker.start)
  render(<ScreenCapturePage />)
  const tick = () => act(async () => ticker.tick())
  return { session, tick }
}

describe('画面キャプチャのページ', () => {
  beforeEach(() => {
    mocks.supported = true
    vi.clearAllMocks()
    mocks.createCaptureSound.mockReturnValue(mocks.sound)
    let count = 0
    URL.createObjectURL = vi.fn(() => `blob:test/${++count}`)
    URL.revokeObjectURL = vi.fn()
  })

  it('記録を開始すると、画面が切り替わるたびに撮った画像を一覧に出す', async () => {
    const { session, tick } = setup()

    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    expect(screen.getByRole('status')).toHaveTextContent('記録中です')
    expect(screen.getByRole('combobox', { name: '自動で終了するまで' })).toBeDisabled()

    session.show(solid(10))
    await tick()
    await tick()
    session.show(solid(200))
    await tick()
    await tick()

    const list = screen.getByRole('list')
    expect(
      within(list)
        .getAllByRole('img')
        .map((img) => img.getAttribute('alt')),
    ).toEqual(['1枚目', '2枚目'])
    expect(screen.getByRole('heading', { name: '撮影した画像(2枚)' })).toBeInTheDocument()
  })

  it('範囲を指定してから記録を始める', async () => {
    const { session, tick } = setup()
    mocks.startTabCapture.mockResolvedValue(session)
    const grab = vi.spyOn(session, 'grab')
    await userEvent.click(screen.getByRole('checkbox', { name: /自動ページ送り/ }))
    await userEvent.click(screen.getByRole('checkbox', { name: '範囲を指定して撮影' }))
    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    const confirm = screen.getByRole('button', { name: 'この範囲で記録開始' })
    expect(confirm).toBeDisabled()

    const area = screen.getByTestId('region-area')
    area.setPointerCapture = vi.fn()
    area.getBoundingClientRect = () => new DOMRect(10, 20, 500, 250)
    fireEvent.pointerDown(area, { isPrimary: true, button: 0, clientX: 410, clientY: 220 })
    fireEvent.pointerUp(area, { isPrimary: true, clientX: 110, clientY: 70 })
    await userEvent.click(confirm)
    await tick()

    expect(screen.getByRole('status')).toHaveTextContent('記録中です')
    expect(grab).toHaveBeenLastCalledWith(expect.objectContaining({ x: 200, y: 100, width: 600 }))
  })

  it('停止すると、開始ボタンに戻り理由を表示する', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: '開始' }))

    await userEvent.click(screen.getByRole('button', { name: '停止' }))

    expect(screen.getByRole('button', { name: '開始' })).toBeEnabled()
    expect(screen.getByRole('status')).toHaveTextContent('停止しました。')
  })

  it('選んだ秒数、画面が変わらなければ自動で終了する', async () => {
    // フックは描画時の Date.now を使うため、描画より前に差し替える。
    const now = vi.spyOn(Date, 'now').mockReturnValue(0)
    const { session, tick } = setup()
    await userEvent.selectOptions(screen.getByRole('combobox', { name: '自動で終了するまで' }), '5')
    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    session.show(solid(10))
    await tick()
    await tick()

    now.mockReturnValue(5000)
    await tick()

    expect(screen.getByRole('status')).toHaveTextContent(
      '5秒間、画面が変わらなかったため終了しました。',
    )
    expect(session.stopped).toBe(true)
    vi.restoreAllMocks()
  })

  it('撮った画像を ZIP でダウンロードできる', async () => {
    const { session, tick } = setup()
    const zip = new Blob(['zip'])
    mocks.createZip.mockResolvedValue(zip)
    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    session.show(solid(10))
    await tick()
    await tick()

    await userEvent.click(screen.getByRole('button', { name: 'ZIP でダウンロード' }))

    expect(mocks.createZip).toHaveBeenCalledWith([expect.any(Blob)])
    expect(mocks.downloadBlob).toHaveBeenCalledWith(
      zip,
      expect.stringMatching(/^capture-\d{8}-\d{6}\.zip$/),
    )
  })

  it('画像を1枚ずつ削除できる', async () => {
    const { session, tick } = setup()
    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    session.show(solid(10))
    await tick()
    await tick()

    await userEvent.click(screen.getByRole('button', { name: '1枚目を削除' }))

    expect(screen.getByText('撮影した画像はまだありません。')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'ZIP でダウンロード' })).toBeDisabled()
  })

  it('撮影したときと、自動で終了したときに音を鳴らす', async () => {
    // フックは描画時の Date.now を使うため、描画より前に差し替える。
    const now = vi.spyOn(Date, 'now').mockReturnValue(0)
    const { session, tick } = setup()
    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    session.show(solid(10))
    await tick()
    await tick()
    expect(mocks.sound.capture).toHaveBeenCalledTimes(1)
    expect(mocks.sound.finish).not.toHaveBeenCalled()

    now.mockReturnValue(10_000)
    await tick()

    expect(mocks.sound.finish).toHaveBeenCalledTimes(1)
    vi.restoreAllMocks()
  })

  it('停止ボタンで終えたときは、終了の音を鳴らさない', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: '開始' }))

    await userEvent.click(screen.getByRole('button', { name: '停止' }))

    expect(mocks.sound.finish).not.toHaveBeenCalled()
  })

  it('音をオフにすると、撮影しても鳴らさない', async () => {
    const { session, tick } = setup()
    const checkbox = screen.getByRole('checkbox', { name: '撮影時に音を鳴らす' })
    expect(checkbox).toBeChecked()

    await userEvent.click(checkbox)
    await userEvent.click(screen.getByRole('button', { name: '開始' }))
    session.show(solid(10))
    await tick()
    await tick()

    expect(screen.getAllByRole('img')).toHaveLength(1)
    expect(mocks.sound.capture).not.toHaveBeenCalled()
  })

  it('記録中に音をオフにすると、それ以降は鳴らさない', async () => {
    const { session, tick } = setup()
    await userEvent.click(screen.getByRole('button', { name: '開始' }))

    await userEvent.click(screen.getByRole('checkbox', { name: '撮影時に音を鳴らす' }))
    session.show(solid(10))
    await tick()
    await tick()

    expect(mocks.sound.capture).not.toHaveBeenCalled()
  })

  it('ページを離れたら、音の準備を解放する', async () => {
    setup()
    await userEvent.click(screen.getByRole('button', { name: '開始' }))

    cleanup()

    expect(mocks.sound.close).toHaveBeenCalled()
  })

  it('画像がないときは、ダウンロードと削除を押せない', () => {
    setup()

    expect(screen.getByRole('button', { name: 'ZIP でダウンロード' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'すべて削除' })).toBeDisabled()
  })

  it('対応していないブラウザでは、理由を表示して開始できない', () => {
    mocks.supported = false
    setup()

    expect(screen.getByRole('alert')).toHaveTextContent('パソコンの Chrome または Edge')
    expect(screen.queryByRole('button', { name: '開始' })).not.toBeInTheDocument()
  })
})
