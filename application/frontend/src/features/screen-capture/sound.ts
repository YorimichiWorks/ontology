/**
 * 撮影と終了を、音で利用者に知らせる。対象のアプリを全画面にしていると、ブラウザの画面が見えないため。
 *
 * ブラウザは、利用者の操作なしに音を鳴らし始めることを止める。そのため、ボタンのクリックなど
 * 利用者の操作の中で `createCaptureSound()` を呼ぶ。一度作れば、タブが背後に回っても鳴らせる。
 */
export interface CaptureSound {
  /** 1枚撮ったとき。高い音を短く1回。 */
  capture(): void
  /** 自動で終えたとき。撮影の音と区別できるよう、下がる2音。 */
  finish(): void
  close(): void
}

const VOLUME = 0.2

/** Web Audio API を使えないブラウザでは `null` を返し、音なしで動かす。 */
export function createCaptureSound(): CaptureSound | null {
  if (typeof AudioContext === 'undefined') return null
  const context = new AudioContext()
  void context.resume()

  const beep = (frequency: number, delaySeconds: number, durationSeconds: number) => {
    const startAt = context.currentTime + delaySeconds
    const endAt = startAt + durationSeconds
    const oscillator = context.createOscillator()
    const gain = context.createGain()
    oscillator.type = 'sine'
    oscillator.frequency.value = frequency
    // 急に始めたり止めたりすると「プツッ」と鳴るため、音量をなめらかに上げ下げする。
    gain.gain.setValueAtTime(0.0001, startAt)
    gain.gain.exponentialRampToValueAtTime(VOLUME, startAt + 0.01)
    gain.gain.exponentialRampToValueAtTime(0.0001, endAt)
    oscillator.connect(gain).connect(context.destination)
    oscillator.start(startAt)
    oscillator.stop(endAt + 0.02)
  }

  return {
    capture: () => beep(1320, 0, 0.1),
    finish: () => {
      beep(880, 0, 0.15)
      beep(587, 0.2, 0.35)
    },
    close: () => void context.close(),
  }
}
