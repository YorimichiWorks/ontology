import { webcrypto } from 'node:crypto'
import '@testing-library/jest-dom/vitest'
import { MotionGlobalConfig } from 'motion'

// アニメーションを即座に終わらせ、遷移の完了を待たずに検証できるようにする。
MotionGlobalConfig.skipAnimations = true

// jsdom にない API。Radix のポップアップ(ツールチップ、メニュー)が使う。
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub

afterEach(() => {
  localStorage.clear()
  document.documentElement.classList.remove('dark')
})

Object.defineProperty(globalThis.crypto, 'subtle', { value: webcrypto.subtle, configurable: true })
