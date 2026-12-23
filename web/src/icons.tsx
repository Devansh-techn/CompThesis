// Inline SVG icons (Lucide-style strokes); decorative ones are aria-hidden.
const base = { fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, viewBox: '0 0 24 24', 'aria-hidden': true }
export const Logo = () => (<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="6" fill="#fff" /><path d="M8 22V10h4v12zm6 0V14h4v8zm6 0V7h4v15z" fill="#0f172a" /></svg>)
export const Download = () => (<svg {...base}><path d="M12 3v12" /><path d="m7 10 5 5 5-5" /><path d="M5 21h14" /></svg>)
export const Check = () => (<svg {...base}><circle cx="12" cy="12" r="9" /><path d="m8 12 3 3 5-6" /></svg>)
export const Cross = () => (<svg {...base}><circle cx="12" cy="12" r="9" /><path d="m9 9 6 6M15 9l-6 6" /></svg>)
export const Upload = () => (<svg {...base}><path d="M12 21V9" /><path d="m7 14 5-5 5 5" /><path d="M5 3h14" /></svg>)
export const Down = () => (<svg {...base}><path d="M12 5v14" /><path d="m19 12-7 7-7-7" /></svg>)
export const Up = () => (<svg {...base}><path d="M12 19V5" /><path d="m5 12 7-7 7 7" /></svg>)
export const Minus = () => (<svg {...base}><path d="M5 12h14" /></svg>)
