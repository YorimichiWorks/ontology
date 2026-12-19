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
