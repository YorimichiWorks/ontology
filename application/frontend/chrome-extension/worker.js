/* global chrome, window, document, requestAnimationFrame, console */
// manifest の接続許可に加え、ポートも含めて呼び出し元を限定する。
const origins = ['http://localhost:5173', 'http://127.0.0.1:5173']
let current = null

function finish(job) {
  if (current !== job || job.closed) return
  job.closed = true
  job.port.disconnect()
  void chrome.action.setBadgeText({ text: '' })
  // 選択中に終える場合は、対象タブに残った選択枠を消す。
  if (job.selecting) {
    void chrome.scripting
      .executeScript({ target: job.target, func: () => window.ontologyCancelSelection?.() })
      .catch(() => {})
  }
  if (job.attached) {
    void chrome.debugger
      .detach(job.target)
      .catch(() => {})
      .finally(() => {
        current = null
      })
  } else if (!job.target) current = null
}

/**
 * 対象タブに選択枠を出し、ドラッグした範囲を返す。Esc などで取り消した場合は null。
 * `executeScript` で対象タブに送るため、外の変数や関数は参照できない。
 */
function selectArea() {
  return new Promise((resolve) => {
    // アプリ側の MIN_REGION_PIXELS と同じ大きさ(CSS の画素)。
    const minSize = 32
    const overlay = document.createElement('div')
    overlay.style.cssText =
      'position:fixed;inset:0;z-index:2147483647;cursor:crosshair;touch-action:none;' +
      'user-select:none;background:rgba(0,0,0,0.2)'
    const hint = document.createElement('div')
    hint.textContent = '撮影する範囲をドラッグしてください(Esc で取り消し)'
    hint.style.cssText =
      'position:absolute;top:8px;left:50%;transform:translateX(-50%);padding:6px 12px;' +
      'border-radius:6px;background:#111;color:#fff;font:14px sans-serif;white-space:nowrap'
    const box = document.createElement('div')
    box.style.cssText =
      'position:absolute;box-sizing:border-box;border:2px solid #3b82f6;' +
      'background:rgba(59,130,246,0.2)'
    box.hidden = true
    overlay.append(hint, box)

    let from = null
    const point = (event) => ({
      x: Math.min(window.innerWidth, Math.max(0, event.clientX)),
      y: Math.min(window.innerHeight, Math.max(0, event.clientY)),
    })
    const ratio = ({ x, y }) => ({ x: x / window.innerWidth, y: y / window.innerHeight })

    const close = (area) => {
      window.removeEventListener('keydown', onKeyDown, true)
      delete window.ontologyCancelSelection
      // クリックの後に消し、ページが描き直されてから返す。選択枠を撮影しないため。
      requestAnimationFrame(() => {
        overlay.remove()
        requestAnimationFrame(() => resolve(area))
      })
    }
    function onKeyDown(event) {
      if (event.key !== 'Escape') return
      event.preventDefault()
      event.stopPropagation()
      close(null)
    }

    // ページ側の操作(クリックでのページ送りや、フォーカスの移動)を起こさない。
    for (const type of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'click']) {
      overlay.addEventListener(type, (event) => {
        event.preventDefault()
        event.stopPropagation()
      })
    }
    overlay.addEventListener('pointerdown', (event) => {
      if (!event.isPrimary || event.button !== 0) return
      overlay.setPointerCapture(event.pointerId)
      from = point(event)
    })
    overlay.addEventListener('pointermove', (event) => {
      if (!from) return
      const to = point(event)
      box.hidden = false
      box.style.left = `${Math.min(from.x, to.x)}px`
      box.style.top = `${Math.min(from.y, to.y)}px`
      box.style.width = `${Math.abs(to.x - from.x)}px`
      box.style.height = `${Math.abs(to.y - from.y)}px`
    })
    overlay.addEventListener('pointerup', (event) => {
      if (!from) return
      const start = from
      const to = point(event)
      from = null
      // 小さすぎる場合は、もう一度ドラッグしてもらう。
      if (Math.abs(to.x - start.x) < minSize || Math.abs(to.y - start.y) < minSize) {
        box.hidden = true
        return
      }
      close({
        from: ratio(start),
        to: ratio(to),
        width: window.innerWidth,
        height: window.innerHeight,
      })
    })

    window.addEventListener('keydown', onKeyDown, true)
    window.ontologyCancelSelection = () => close(null)
    const root = document.fullscreenElement ?? document.documentElement
    root.append(overlay)
  })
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
  const job = {
    port,
    target: null,
    attached: false,
    closed: false,
    sending: false,
    selectRegion: false,
    selecting: false,
  }
  current = job
  port.onDisconnect.addListener(() => finish(job))
  void chrome.action.setBadgeText({ text: '選択' })
  port.postMessage('waiting')
  port.onMessage.addListener(async (message) => {
    if (message === 'select-region') {
      job.selectRegion = true
      return
    }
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
    let area
    if (job.selectRegion) {
      job.port.postMessage('selecting')
      job.selecting = true
      try {
        const [injection] = await chrome.scripting.executeScript({
          target: job.target,
          func: selectArea,
        })
        area = injection?.result
      } catch (error) {
        // 選択枠を出せないページでは、アプリの静止画の上で指定してもらう。
        console.warn('選択枠を表示できませんでした', error)
      }
      job.selecting = false
      if (job.closed) return
      if (area === null) {
        job.port.postMessage('cancelled')
        finish(job)
        return
      }
    }
    // streamId はすぐに使わないと失効するため、範囲を選んだ後で取得する。
    const streamId = await chrome.tabCapture.getMediaStreamId({
      targetTabId: tab.id,
      consumerTabId,
    })
    if (job.closed) return
    void chrome.action.setBadgeText({ text: job.port.name === 'ArrowLeft' ? '←' : '→' })
    job.port.postMessage(area ? { streamId, area } : { streamId })
  } catch (error) {
    console.warn('撮影を開始できませんでした', error)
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
