function mockEvent<T extends unknown[]>() {
  let listener: (...args: T) => void
  return {
    addListener(callback: typeof listener) {
      listener = callback
    },
    emit(...args: T) {
      return listener(...args)
    },
  }
}

async function setup() {
  const port = {
    sender: { origin: 'http://localhost:5173', frameId: 0, tab: { id: 1 } },
    name: 'ArrowLeft',
    onDisconnect: mockEvent<[]>(),
    onMessage: mockEvent<[string]>(),
    disconnect: vi.fn(),
    postMessage: vi.fn(),
  }
  const chrome = {
    runtime: { onConnectExternal: mockEvent<[typeof port]>() },
    tabs: { onUpdated: mockEvent<[number, { status: string }]>() },
    action: { onClicked: mockEvent<[{ id: number; url: string }]>(), setBadgeText: vi.fn() },
    debugger: {
      attach: vi.fn(),
      sendCommand: vi.fn(),
      detach: vi.fn(async () => {}),
      onDetach: mockEvent<[{ tabId: number }]>(),
    },
    scripting: {
      executeScript: vi
        .fn<(injection: { func: () => unknown }) => Promise<{ result?: unknown }[]>>()
        .mockResolvedValue([]),
    },
    tabCapture: { getMediaStreamId: vi.fn(async () => 'stream') },
  }
  vi.stubGlobal('chrome', chrome)
  vi.resetModules()
  await vi.importActual('../../../chrome-extension/worker.js')
  return { chrome, port }
}

afterEach(() => vi.unstubAllGlobals())

it('対象タブだけを撮影し、同じタブへ左矢印を送る。再読み込みで接続を解除する', async () => {
  const { chrome, port } = await setup()
  chrome.runtime.onConnectExternal.emit(port)
  expect(port.postMessage).toHaveBeenCalledWith('waiting')
  await chrome.action.onClicked.emit({ id: 7, url: 'https://example.org/' })
  expect(chrome.tabCapture.getMediaStreamId).toHaveBeenCalledWith({
    consumerTabId: 1,
    targetTabId: 7,
  })
  expect(port.postMessage).toHaveBeenCalledWith({ streamId: 'stream' })
  await port.onMessage.emit('advance')
  expect(chrome.debugger.sendCommand.mock.calls).toEqual(
    ['rawKeyDown', 'keyUp'].map((type) => [
      { tabId: 7 },
      'Input.dispatchKeyEvent',
      { key: 'ArrowLeft', code: 'ArrowLeft', windowsVirtualKeyCode: 37, type },
    ]),
  )
  expect(port.postMessage).toHaveBeenLastCalledWith('sent')
  chrome.tabs.onUpdated.emit(7, { status: 'loading' })
  expect(chrome.debugger.detach).toHaveBeenCalledWith({ tabId: 7 })
  await port.onMessage.emit('advance')
  expect(chrome.debugger.sendCommand).toHaveBeenCalledTimes(2)
})

it('許可していないポートからの接続は拒否する', async () => {
  const { chrome, port } = await setup()
  port.sender.origin = 'http://localhost:1234'
  chrome.runtime.onConnectExternal.emit(port)
  expect(port.disconnect).toHaveBeenCalled()
  expect(port.postMessage).not.toHaveBeenCalled()
})

it('タブの選択待ちを停止したら拡張機能との接続を閉じる', async () => {
  const { startTabCapture } = await import('@/features/screen-capture/tab-capture')
  const port = {
    onDisconnect: mockEvent<[]>(),
    onMessage: mockEvent<[string]>(),
    disconnect: vi.fn(),
    postMessage: vi.fn(),
  }
  const connect = vi.fn(() => port)
  vi.stubGlobal('chrome', { runtime: { connect } })
  const controller = new AbortController()
  const pending = startTabCapture('ArrowRight', controller.signal)
  port.onMessage.emit('waiting')
  controller.abort()
  await expect(pending).rejects.toThrow()
  expect(connect).toHaveBeenCalledWith('mnnlopllicgklooflihkdmcjnjakiokb', { name: 'ArrowRight' })
  expect(port.disconnect).toHaveBeenCalledOnce()
})

const area = { from: { x: 0.1, y: 0.2 }, to: { x: 0.5, y: 0.8 }, width: 800, height: 600 }
const target = { id: 7, url: 'https://example.org/' }

async function setupSelection() {
  const context = await setup()
  context.chrome.runtime.onConnectExternal.emit(context.port)
  await context.port.onMessage.emit('select-region')
  return context
}

it('対象タブで選んだ範囲を、streamId と一緒に返す', async () => {
  const { chrome, port } = await setupSelection()
  chrome.scripting.executeScript.mockResolvedValue([{ result: area }])
  await chrome.action.onClicked.emit(target)
  expect(port.postMessage).toHaveBeenCalledWith('selecting')
  expect(port.postMessage).toHaveBeenLastCalledWith({ streamId: 'stream', area })
})

it('選択を取り消したら、撮影せずに終える', async () => {
  const { chrome, port } = await setupSelection()
  chrome.scripting.executeScript.mockResolvedValue([{ result: null }])
  await chrome.action.onClicked.emit(target)
  expect(port.postMessage).toHaveBeenLastCalledWith('cancelled')
  expect(chrome.tabCapture.getMediaStreamId).not.toHaveBeenCalled()
  expect(chrome.debugger.detach).toHaveBeenCalledWith({ tabId: 7 })
})

it('選択枠を出せないページでは、範囲なしで撮影を始める', async () => {
  const { chrome, port } = await setupSelection()
  chrome.scripting.executeScript.mockRejectedValue(new Error('cannot access'))
  await chrome.action.onClicked.emit(target)
  expect(port.postMessage).toHaveBeenLastCalledWith({ streamId: 'stream' })
})

it('選択中にアプリが停止したら、選択枠を消して撮影しない', async () => {
  const { chrome, port } = await setupSelection()
  let finishSelection: (value: { result: null }[]) => void = () => {}
  chrome.scripting.executeScript.mockImplementationOnce(
    () => new Promise((resolve) => (finishSelection = resolve)),
  )
  const clicked = chrome.action.onClicked.emit(target)
  await vi.waitFor(() => expect(chrome.scripting.executeScript).toHaveBeenCalledOnce())
  port.onDisconnect.emit()
  expect(chrome.scripting.executeScript).toHaveBeenCalledTimes(2)
  finishSelection([{ result: null }])
  await clicked
  expect(chrome.tabCapture.getMediaStreamId).not.toHaveBeenCalled()
  expect(port.postMessage).not.toHaveBeenCalledWith('cancelled')
})

describe('対象タブの選択枠', () => {
  async function show() {
    const { chrome } = await setupSelection()
    await chrome.action.onClicked.emit(target)
    const selectArea = chrome.scripting.executeScript.mock.calls[0]![0].func
    vi.stubGlobal('requestAnimationFrame', (callback: () => void) => callback())
    const result = selectArea() as Promise<unknown>
    const overlay = document.documentElement.lastElementChild as HTMLElement
    overlay.setPointerCapture = vi.fn()
    const drag = (type: string, x: number, y: number) => {
      const event = new MouseEvent(type, { clientX: x, clientY: y, button: 0 })
      Object.defineProperty(event, 'isPrimary', { value: true })
      overlay.dispatchEvent(event)
    }
    return { result, overlay, drag }
  }

  it('ドラッグした範囲を割合で返し、枠を消す', async () => {
    const { result, overlay, drag } = await show()
    const { innerWidth: width, innerHeight: height } = window
    // 小さすぎるドラッグは、選び直しになる。
    drag('pointerdown', 10, 10)
    drag('pointerup', 20, 20)
    expect(overlay.isConnected).toBe(true)

    drag('pointerdown', width / 2, height / 2)
    drag('pointerup', width + 100, height + 100)

    await expect(result).resolves.toEqual({
      from: { x: 0.5, y: 0.5 },
      to: { x: 1, y: 1 },
      width,
      height,
    })
    expect(overlay.isConnected).toBe(false)
  })

  it('Esc で取り消す', async () => {
    const { result, overlay } = await show()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await expect(result).resolves.toBeNull()
    expect(overlay.isConnected).toBe(false)
  })
})
