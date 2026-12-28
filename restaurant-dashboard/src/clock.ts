/** Without an API address the app runs on invented data, on a Friday evening at 19:40. */
export const API_URL: string = import.meta.env?.VITE_API_URL ?? ''
export const DEMO = !API_URL

const DEMO_START = Date.parse('2026-12-18T19:40:00+08:00')
const opened = Date.now()

export const now = () => (DEMO ? DEMO_START + Date.now() - opened : Date.now())
