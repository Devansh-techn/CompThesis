import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { explain, useAccount } from './account'
import { fmt, type Landing } from './api'
import { Brand } from './brand'
import { useGuess } from './guess'
import { Hatch } from './rule'
import { useWidth } from './ui'

export type Mode = 'sign-in' | 'sign-up' | 'forgot' | 'reset'

function Field({ label, type = 'text', value, onChange, error, hint, auto }: { label: string; type?: string; value: string; onChange: (v: string) => void; error?: string; hint?: string; auto: string }) {
  const id = useId()
  const [seen, setSeen] = useState(false)
  const secret = type === 'password'
  return (
    <div className={`field${error ? ' bad' : ''}`}>
      <label htmlFor={id}>{label}</label>
      <div><input id={id} type={secret && seen ? 'text' : type} value={value} autoComplete={auto} onChange={(e) => onChange(e.target.value)} aria-invalid={!!error} aria-describedby={error || hint ? `${id}-n` : undefined} />
        {secret && <button type="button" onClick={() => setSeen(!seen)} aria-pressed={seen}>{seen ? 'Hide' : 'Show'}</button>}</div>
      {(error || hint) && <span id={`${id}-n`} role={error ? 'alert' : undefined}>{error ?? hint}</span>}
    </div>
  )
}

/** The side panel keeps the reader's own guess in view, so the page still belongs to what they were doing. */
function Side({ land }: { land: Landing | null }) {
  const [ref, W] = useWidth<HTMLDivElement>()
  const [guess] = useGuess()
  const id = useId()
  const s = land?.story
  const max = s ? Math.max(s.price, guess ?? 0) * 1.02 : 1, x = (v: number) => (v / max) * W
  return (
    <div className="side-art" ref={ref}>
      {s && W > 0 && <>
        <p>{guess != null ? <>You said <span className="num yours">{fmt.inr(guess)}</span> for a share of {s.name}. The market says <span className="num">{fmt.price(s.price)}</span>.</> : <>A share of {s.name} costs <span className="num">{fmt.price(s.price)}</span>. The working behind ours is inside.</>}</p>
        <svg width={W} height="72" role="img" aria-label={guess != null ? `Your guess ${fmt.inr(guess)} against the price ${fmt.price(s.price)}` : `Price ${fmt.price(s.price)}`}>
          <defs><Hatch id={id} color="var(--cover-ink)" gap={7} weight={0.6} /></defs>
          <rect x="0.5" y="8.5" width={x(s.price) - 1} height="55" fill={`url(#${id})`} stroke="var(--cover-ink)" className="draw" />
          {guess != null && <path d={`M${x(guess)} 0V72`} stroke="var(--yours)" strokeWidth="4" />}
        </svg>
      </>}
    </div>
  )
}

const okEmail = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim())
const badPassword = (p: string) => (p.length < 8 || !/[a-z]/i.test(p) || !/\d/.test(p) ? 'Use at least 8 characters, with a letter and a number.' : undefined)

export function AccountPage({ mode, land, next }: { mode: Mode; land: Landing | null; next: string }) {
  const acc = useAccount()
  const [f, setF] = useState({ name: '', email: '', password: '' })
  const [errs, setErrs] = useState<Record<string, string | undefined>>({})
  const [msg, setMsg] = useState<string | null>(null)
  const [sent, setSent] = useState<'confirm' | 'reset' | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (v: string) => { setF({ ...f, [k]: v }); setErrs({ ...errs, [k]: undefined }) }
  const go = () => { location.hash = next }
  const run = async (work: () => Promise<void>) => { setBusy(true); setMsg(null); try { await work() } catch (e) { setMsg(explain(e)) } finally { setBusy(false) } }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const bad: Record<string, string | undefined> = {
      name: mode === 'sign-up' && !f.name.trim() ? 'Enter your name.' : undefined,
      email: mode !== 'reset' && !okEmail(f.email) ? 'Enter an email address, like name@example.com.' : undefined,
      password: mode === 'sign-in' ? (f.password ? undefined : 'Enter your password.') : mode === 'forgot' ? undefined : badPassword(f.password),
    }
    setErrs(bad)
    if (Object.values(bad).some(Boolean)) { requestAnimationFrame(() => document.querySelector<HTMLInputElement>('.field.bad input')?.focus()); return }
    void run(async () => {
      if (mode === 'sign-in') { await acc.signIn(f.email, f.password); go() }
      else if (mode === 'sign-up') { const r = await acc.signUp(f.name, f.email, f.password); if (r.sent) setSent('confirm'); else go() }
      else if (mode === 'forgot') { await acc.forgot(f.email); setSent('reset') }
      else { await acc.setPassword(f.password); go() }
      setF((x) => ({ ...x, password: '' }))
    })
  }
  const shell = (title: string, body: ReactNode, foot?: ReactNode) => (
    <div className="account">
      <div className="cover"><Brand /><Side land={land} /></div>
      <main><div className="form"><h1>{title}</h1>{body}{foot && <p className="foot">{foot}</p>}</div></main>
    </div>
  )

  if (acc.ready && !acc.enabled) return shell(mode === 'sign-up' ? 'Create an account' : 'Sign in', <>
    <p className="lede">Accounts are not connected on this copy of CompThesis, so there is nothing to sign in to. You can go straight in.</p>
    <button className="cta" onClick={() => { acc.open(); go() }}>Open CompThesis</button></>)
  if (sent) return shell('Check your email', <>
    <p className="lede">{sent === 'confirm' ? <>If {f.email} can be used, a link is on its way. Open it to confirm the address, and you will be signed in.</> : <>If there is an account for {f.email}, a link to choose a new password is on its way.</>}</p>
    {sent === 'confirm' && <button className="btn" disabled={busy} onClick={() => run(async () => { await acc.resend(f.email); setMsg('Sent again.') })}>Send it again</button>}
    {msg && <p className="status" role="status">{msg}</p>}</>, <a href="#/sign-in">Back to sign in</a>)

  const T = { 'sign-in': 'Sign in', 'sign-up': 'Create an account', forgot: 'Reset your password', reset: 'Choose a new password' }[mode]
  const B = { 'sign-in': ['Sign in', 'Signing in'], 'sign-up': ['Create account', 'Creating your account'], forgot: ['Send the link', 'Sending'], reset: ['Save password', 'Saving'] }[mode]
  return shell(T, <>
    {acc.expired && mode === 'sign-in' && <p className="notice" role="status">You were signed out after a while. Sign in to carry on where you were.</p>}
    {acc.linkError && mode === 'sign-in' && <p className="error" role="alert">That link did not work: {acc.linkError}. Links last one hour and work once.</p>}
    {mode === 'forgot' && <p className="lede">Enter your email and we will send a link to choose a new one.</p>}
    <form onSubmit={submit} noValidate>
      {mode === 'sign-up' && <Field label="Name" value={f.name} onChange={set('name')} error={errs.name} auto="name" />}
      {mode !== 'reset' && <Field label="Email" type="email" value={f.email} onChange={set('email')} error={errs.email} auto={mode === 'sign-in' ? 'username' : 'email'} />}
      {mode !== 'forgot' && <Field label={mode === 'reset' ? 'New password' : 'Password'} type="password" value={f.password} onChange={set('password')} error={errs.password} hint={mode === 'sign-in' ? undefined : 'At least 8 characters, with a letter and a number'} auto={mode === 'sign-in' ? 'current-password' : 'new-password'} />}
      {mode === 'sign-in' && <a className="forgot" href="#/forgot">Forgot your password?</a>}
      {msg && <p className="error" role="alert">{msg}</p>}
      <button className="cta" type="submit" disabled={busy || !acc.ready}>{busy ? B[1] : B[0]}</button>
    </form>
    {acc.google && (mode === 'sign-in' || mode === 'sign-up') && <button className="btn wide-btn" disabled={busy} onClick={() => run(acc.withGoogle)}>Continue with Google</button>}
    {(mode === 'sign-in' || mode === 'sign-up') && <button className="textlink" onClick={() => { acc.open(); go() }}>Look around without an account</button>}
  </>, mode === 'sign-in' ? <>New here? <a href="#/sign-up">Create an account</a></> : mode === 'sign-up' ? <>Already have one? <a href="#/sign-in">Sign in</a></> : <a href="#/sign-in">Back to sign in</a>)
}
