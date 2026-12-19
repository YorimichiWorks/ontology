/* global chrome */
// manifest の接続許可に加え、ポートも含めて呼び出し元を限定する。
const origins = ['http://localhost:5173', 'http://127.0.0.1:5173']
let current = null

function finish(job) {
  if (current !== job || job.closed) return
  job.closed = true
  job.port.disconnect()
  void chrome.action.setBadgeText({ text: '' })
  if (job.attached) {
    void chrome.debugger
      .detach(job.target)
      .catch(() => {})
      .finally(() => {
        current = null
      })
  } else if (!job.target) current = null
}

chrome.runtime.onConnectExternal.addListener((port) => {
  const sender = port.sender
  if (
    current ||
    !sender.tab ||
    sender.frameId !== 0 ||
    !origins.includes(sender.origin) ||
    !['ArrowLeft', 'ArrowRight'].includes(port.name)
  ) {
    port.disconnect()
    return
  }
  const job = { port, target: null, attached: false, closed: false, sending: false }
  current = job
  port.onDisconnect.addListener(() => finish(job))
  void chrome.action.setBadgeText({ text: '選択' })
  port.postMessage('waiting')
  port.onMessage.addListener(async (message) => {
    if (message !== 'advance' || !job.attached || job.closed || job.sending) return
    job.sending = true
    const key = port.name
    const params = { key, code: key, windowsVirtualKeyCode: key === 'ArrowLeft' ? 37 : 39 }
    try {
      for (const type of ['rawKeyDown', 'keyUp']) {
        await chrome.debugger.sendCommand(job.target, 'Input.dispatchKeyEvent', { ...params, type })
      }
      if (!job.closed) port.postMessage('sent')
    } catch {
      finish(job)
    } finally {
      job.sending = false
    }
  })
})

chrome.action.onClicked.addListener(async (tab) => {
  const job = current
  if (!job || job.closed) return
  const consumerTabId = job.port.sender.tab.id
  if (job.target || tab.id === consumerTabId || !/^https?:/.test(tab.url)) {
    finish(job)
    return
  }
  job.target = { tabId: tab.id }
  try {
    await chrome.debugger.attach(job.target, '1.3')
    job.attached = true
    if (job.closed) {
      await chrome.debugger.detach(job.target).catch(() => {})
      current = null
      return
    }
    const streamId = await chrome.tabCapture.getMediaStreamId({
      targetTabId: tab.id,
      consumerTabId,
    })
    if (job.closed) return
    void chrome.action.setBadgeText({ text: job.port.name === 'ArrowLeft' ? '←' : '→' })
    job.port.postMessage({ streamId })
  } catch {
    finish(job)
    if (!job.attached) current = null
  }
})

chrome.debugger.onDetach.addListener(({ tabId }) => {
  if (current?.target?.tabId === tabId) finish(current)
})
chrome.tabs.onUpdated.addListener((id, change) => {
  if (current?.target?.tabId === id && change.status === 'loading') finish(current)
})
