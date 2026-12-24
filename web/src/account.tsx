import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { GoTrueClient, Session } from '@supabase/auth-js'
import { api, type Accounts } from './api'

/** Accounts: Supabase checks the password, our server keeps the session. No accounts configured means an open copy, as on your own computer. */
/** A guest looks around without an account: everything opens, files stay behind the sign-in. */
export type Person = { name: string | null; email: string | null; guest?: boolean }
const GUEST: Person = { name: null, email: null, guest: true }
type Ctx = {
  ready: boolean; enabled: boolean; google: boolean; person: Person | null; recovery: boolean; expired: boolean; linkError: string | null
  signIn: (email: string, password: string) => Promise<void>; signUp: (name: string, email: string, password: string) => Promise<{ sent: boolean }>
  withGoogle: () => Promise<void>; forgot: (email: string) => Promise<void>; setPassword: (p: string) => Promise<void>; resend: (email: string) => Promise<void>
  signOut: () => Promise<void>; open: () => void
}
const C = createContext<Ctx | null>(null)
export const useAccount = () => useContext(C)!

const OPEN = 'ct-open'
const store = { get: () => { try { return sessionStorage.getItem(OPEN) === '1' } catch { return false } }, set: (v: boolean) => { try { if (v) sessionStorage.setItem(OPEN, '1'); else sessionStorage.removeItem(OPEN) } catch { /* private window */ } } }
const home = () => `${location.origin}/`

/** What went wrong with an emailed link, before the client tidies the address. */
const firstError = (() => {
  const q = new URLSearchParams(location.search), h = new URLSearchParams(location.hash.replace(/^#/, ''))
  return q.get('error_description') ?? h.get('error_description')
})()

export function AccountProvider({ accounts, children }: { accounts: Accounts | null | undefined; children: ReactNode }) {
  const client = useRef<GoTrueClient | null>(null)
  const [ready, setReady] = useState(false)
  const [person, setPerson] = useState<Person | null>(null)
  const [google, setGoogle] = useState(false)
  const [recovery, setRecovery] = useState(false)
  const [expired, setExpired] = useState(false)
  const leaving = useRef(false), was = useRef(false)

  const adopt = useCallback(async (s: Session | null) => {
    if (!s) { setPerson(store.get() ? GUEST : null); return }
    try {
      const p = await api.openSession(s.access_token)
      was.current = true; store.set(false); setExpired(false); setPerson(p)
    } catch { setPerson(null) }
  }, [])

  useEffect(() => {
    if (accounts === undefined) return
    if (accounts === null) { setPerson(store.get() ? GUEST : null); setReady(true); return }
    let off = () => {}, alive = true
    void (async () => {
      const { AuthClient } = await import('@supabase/auth-js')
      const c = new AuthClient({ url: `${accounts.url}/auth/v1`, headers: { apikey: accounts.key }, storageKey: 'ct-auth', flowType: 'pkce', persistSession: true, autoRefreshToken: true, detectSessionInUrl: true })
      if (!alive) return
      client.current = c
      const { data } = await c.getSession()
      await adopt(data.session)
      if (!alive) return
      setReady(true)
      // Work is put off with setTimeout: the client holds a lock while it calls back.
      const sub = c.onAuthStateChange((event, s) => setTimeout(() => {
        if (event === 'PASSWORD_RECOVERY') setRecovery(true)
        if (event === 'TOKEN_REFRESHED' || event === 'SIGNED_IN' || event === 'PASSWORD_RECOVERY') void adopt(s)
        if (event === 'SIGNED_OUT') { if (was.current && !leaving.current) setExpired(true); was.current = false; setPerson(null); void api.closeSession() }
      }, 0))
      off = () => sub.data.subscription.unsubscribe()
      fetch(`${accounts.url}/auth/v1/settings`, { headers: { apikey: accounts.key } }).then((r) => r.json()).then((x) => alive && setGoogle(!!x?.external?.google)).catch(() => {})
    })()
    const lost = () => { if (was.current) { setExpired(true); setPerson(null) } }
    window.addEventListener('ct-signed-out', lost)
    return () => { alive = false; off(); window.removeEventListener('ct-signed-out', lost) }
  }, [accounts, adopt])

  const value = useMemo<Ctx>(() => {
    const c = () => { if (!client.current) throw new Error('The sign-in service is still loading. Try again in a moment'); return client.current }
    const ok = <T extends { error: Error | null }>(r: T) => { if (r.error) throw r.error; return r }
    return {
      ready, enabled: !!accounts, google, person, recovery, expired, linkError: firstError,
      signIn: async (email, password) => { const r = ok(await c().signInWithPassword({ email: email.trim(), password })); await adopt(r.data.session) },
      signUp: async (name, email, password) => {
        const r = ok(await c().signUp({ email: email.trim(), password, options: { data: { full_name: name.trim() }, emailRedirectTo: home() } }))
        await adopt(r.data.session); return { sent: !r.data.session }
      },
      withGoogle: async () => { ok(await c().signInWithOAuth({ provider: 'google', options: { redirectTo: home() } })) },
      forgot: async (email) => { ok(await c().resetPasswordForEmail(email.trim(), { redirectTo: home() })) },
      setPassword: async (password) => { ok(await c().updateUser({ password })); setRecovery(false) },
      resend: async (email) => { ok(await c().resend({ type: 'signup', email: email.trim(), options: { emailRedirectTo: home() } })) },
      signOut: async () => {
        leaving.current = true; was.current = false; store.set(false)
        try { await client.current?.signOut({ scope: 'local' }); await api.closeSession().catch(() => {}) } finally { leaving.current = false; setPerson(null) }
      },
      open: () => { store.set(true); setPerson(GUEST) },
    }
  }, [accounts, ready, google, person, recovery, expired, adopt])
  return <C.Provider value={value}>{children}</C.Provider>
}

/** Supabase's messages, in our words. */
export function explain(e: unknown): string {
  const m = e instanceof Error ? e.message : String(e)
  if (/invalid login credentials/i.test(m)) return 'That email and password do not match an account.'
  if (/email not confirmed/i.test(m)) return 'Confirm your email first. The link is in the message we sent when you signed up.'
  if (/already registered|already exists/i.test(m)) return 'There is already an account with this email. Sign in instead.'
  if (/rate limit|too many|security purposes/i.test(m)) return 'Too many tries in a short time. Wait a minute, then try again.'
  if (/different from the old/i.test(m)) return 'Choose a password you have not used here before.'
  if (/fetch|network/i.test(m)) return 'The sign-in service could not be reached. Check your connection and try again.'
  return /[.]$/.test(m) ? m : `${m}.`
}
