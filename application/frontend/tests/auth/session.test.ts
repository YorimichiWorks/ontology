import { clearSession, isExpired, loadSession, saveSession, sessionFromIdToken } from '@/auth'
import type { AuthSession } from '@/auth'

function makeToken(claims: Record<string, unknown>) {
  const payload = Buffer.from(JSON.stringify(claims)).toString('base64url')
  return `header.${payload}.signature`
}

const session = (expiresAt: number): AuthSession => ({
  idToken: 't',
  email: 'a@example.com',
  name: 'A',
  expiresAt,
})

describe('sessionFromIdToken', () => {
  it('payload から表示用の情報を取り出す', () => {
    const result = sessionFromIdToken(makeToken({ email: 'a@example.com', name: '太郎', exp: 100 }))

    expect(result).toMatchObject({ email: 'a@example.com', name: '太郎', expiresAt: 100 })
  })

  it('exp がないトークンは拒否する', () => {
    expect(() => sessionFromIdToken(makeToken({ email: 'a@example.com' }))).toThrow()
  })

  it('JWT の形でない文字列は拒否する', () => {
    expect(() => sessionFromIdToken('not-a-jwt')).toThrow()
  })
})

describe('session storage', () => {
  beforeEach(() => sessionStorage.clear())

  it('期限内のセッションを復元できる', () => {
    const saved = session(Date.now() / 1000 + 60)
    saveSession(saved)

    expect(loadSession()).toEqual(saved)
  })

  it('期限切れのセッションだけを削除する', () => {
    sessionStorage.setItem('other', 'keep')
    saveSession(session(Date.now() / 1000 - 1))

    expect(loadSession()).toBeNull()
    expect(sessionStorage.getItem('ontology.auth.session')).toBeNull()
    expect(sessionStorage.getItem('other')).toBe('keep')
  })

  it('破棄後は復元できない', () => {
    saveSession(session(Date.now() / 1000 + 60))
    clearSession()

    expect(loadSession()).toBeNull()
  })

  it.each(['{broken', '{}', 'null'])('復元できない保存データを削除する (%s)', (raw) => {
    sessionStorage.setItem('ontology.auth.session', raw)

    expect(loadSession()).toBeNull()
    expect(sessionStorage.getItem('ontology.auth.session')).toBeNull()
  })
})

describe('isExpired', () => {
  it('期限ちょうどは期限切れとみなす', () => {
    expect(isExpired(session(10), 10)).toBe(true)
    expect(isExpired(session(11), 10)).toBe(false)
  })
})
