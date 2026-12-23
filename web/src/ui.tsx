import { Down, Minus, Up } from './icons'

export function Rating({ r }: { r: string }) {
  return <span className={`badge ${r}`}>{r === 'SELL' ? <Down /> : r === 'BUY' ? <Up /> : <Minus />}{r}</span>
}

export function Signed({ x, children }: { x: number; children: React.ReactNode }) {
  return <span className={x < 0 ? 'neg' : 'pos'}>{children}</span>
}

type SliderProps = { id: string; label: string; value: number; min: number; max: number; step: number; show: (v: number) => string; help: string; onChange: (v: number) => void }
export function Slider({ id, label, value, min, max, step, show, help, onChange }: SliderProps) {
  return (
    <div className="slider">
      <label htmlFor={id}>{label}</label>
      <output htmlFor={id}>{show(value)}</output>
      <input id={id} type="range" min={min} max={max} step={step} value={value} aria-describedby={`${id}-h`}
        onChange={(e) => onChange(parseFloat(e.target.value))} />
      <span className="help" id={`${id}-h`}>{help}</span>
    </div>
  )
}
