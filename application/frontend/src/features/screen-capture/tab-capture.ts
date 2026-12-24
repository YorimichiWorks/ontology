import { createCaptureSession } from './capture-session'
import type { TabArea } from './region'
import type { CaptureSession } from './types'

export type Arrow = 'ArrowLeft' | 'ArrowRight'
const extensionId = 'mnnlopllicgklooflihkdmcjnjakiokb'

/** 対象タブの上で範囲を選ぶ時間の上限。 */
const SELECT_TIMEOUT_MS = 120_000

type Message = 'waiting' | 'selecting' | 'cancelled' | 'sent' | { streamId: string; area?: TabArea }

interface Port {
  onMessage: { addListener(fn: (message: Message) => void): void }
  onDisconnect: { addListener(fn: () => void): void }
  postMessage(message: string): void
  disconnect(): void
}

export function startTabCapture(
  key: Arrow,
  signal: AbortSignal,
  selectRegion = false,
): Promise<CaptureSession> {
  return new Promise((resolve, reject) => {
    const { chrome } = window as Window & {
      chrome?: { runtime?: { connect(id: string, options: { name: string }): Port } }
    }
    const port = chrome?.runtime?.connect(extensionId, { name: key })
    if (!port) return reject(new Error())
    let session: CaptureSession | undefined
    let ended: (() => void) | undefined
    let closed = false
    let acknowledge: (() => void) | undefined
    let timeout = window.setTimeout(stop, 5000)
    function stop() {
      if (closed) return
      closed = true
      clearTimeout(timeout)
      port?.disconnect()
      session?.stop()
      acknowledge?.()
      reject(new Error())
      ended?.()
    }
    signal.addEventListener('abort', stop, { once: true })
    port.onDisconnect.addListener(stop)
    port.onMessage.addListener(async (message) => {
      if (closed) return
      clearTimeout(timeout)
      if (message === 'waiting') {
        timeout = window.setTimeout(stop, 30000)
      } else if (message === 'selecting') {
        timeout = window.setTimeout(stop, SELECT_TIMEOUT_MS)
      } else if (message === 'cancelled') {
        // 利用者の取り消しは、エラーとして見せない。
        reject(new DOMException('cancelled', 'NotAllowedError'))
        stop()
      } else if (message === 'sent') {
        acknowledge?.()
        acknowledge = undefined
      } else {
        timeout = window.setTimeout(stop, 10000)
        try {
          const stream = await navigator.mediaDevices.getUserMedia({
            audio: false,
            video: {
              mandatory: { chromeMediaSource: 'tab', chromeMediaSourceId: message.streamId },
            } as MediaTrackConstraints,
          })
          if (closed) {
            stream.getTracks().forEach((track) => track.stop())
            return
          }
          clearTimeout(timeout)
          session = createCaptureSession(stream)
          session.onEnded(stop)
          resolve({
            ...session,
            area: message.area,
            stop,
            onEnded(listener) {
              ended = listener
            },
            advance() {
              return new Promise<void>((done) => {
                if (closed) return done()
                acknowledge = done
                timeout = window.setTimeout(stop, 5000)
                port.postMessage('advance')
              })
            },
          })
        } catch {
          stop()
        }
      }
    })
    if (selectRegion) port.postMessage('select-region')
  })
}
