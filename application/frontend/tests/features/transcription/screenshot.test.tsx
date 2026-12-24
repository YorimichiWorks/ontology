import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Screenshot } from '@/features/transcription/components/Screenshot'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

it('逆方向に指定した範囲を原寸で繰り返し追加し、共有を停止する', async () => {
  const stop = vi.fn()
  const track = {
    getSettings: () => ({ displaySurface: 'browser' }),
    stop,
    addEventListener: vi.fn(),
  }
  vi.stubGlobal('navigator', {
    mediaDevices: {
      getDisplayMedia: async () => ({ getVideoTracks: () => [track], getTracks: () => [track] }),
    },
  })
  const drawImage = vi.fn()
  vi.stubGlobal(
    'OffscreenCanvas',
    class {
      getContext() {
        return { drawImage }
      }
      async convertToBlob() {
        return new Blob(['png'])
      }
    },
  )
  const addFiles = vi.fn()
  const { container } = render(<Screenshot count={0} disabled={false} addFiles={addFiles} />)
  const video = container.querySelector('video')!
  video.play = vi.fn().mockResolvedValue(undefined)
  Object.defineProperties(video, {
    videoWidth: { value: 1000 },
    videoHeight: { value: 500 },
    readyState: { value: 4 },
  })
  fireEvent.click(screen.getByText('スクリーンショットを撮る'))
  const button = await screen.findByText('撮影して追加')
  const area = video.parentElement!
  area.setPointerCapture = vi.fn()
  area.getBoundingClientRect = () => new DOMRect(10, 20, 500, 250)
  fireEvent.pointerDown(area, { isPrimary: true, button: 0, clientX: 410, clientY: 220 })
  fireEvent.pointerUp(area, { isPrimary: true, clientX: 110, clientY: 70 })
  for (const n of [1, 2]) {
    fireEvent.click(button)
    await waitFor(() => expect(addFiles).toHaveBeenCalledTimes(n))
    expect(addFiles.mock.calls[n - 1]![0][0].type).toBe('image/png')
    expect(drawImage).toHaveBeenNthCalledWith(n, video, 200, 100, 600, 300, 0, 0, 600, 300)
  }
  fireEvent.click(screen.getByText('共有を終了'))
  expect(stop).toHaveBeenCalledOnce()
})
