// One set of line icons, 1.5 stroke, always decorative.
const base = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.5, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, viewBox: '0 0 24 24', 'aria-hidden': true }
export const Download = () => (<svg {...base}><path d="M12 4v11" /><path d="m7 10.5 5 5 5-5" /><path d="M5 20h14" /></svg>)
export const Check = () => (<svg {...base}><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>)
export const Flag = () => (<svg {...base}><path d="M6 21V4h11l-2 4 2 4H6" /></svg>)
export const Page = () => (<svg {...base}><path d="M6 3h8l4 4v14H6z" /><path d="M14 3v4h4" /><path d="M9 12h6M9 16h6" /></svg>)
export const Chevron = () => (<svg {...base}><path d="m6 9 6 6 6-6" /></svg>)
export const Search = () => (<svg {...base}><circle cx="10.5" cy="10.5" r="6.5" /><path d="m15.5 15.5 5 5" /></svg>)
