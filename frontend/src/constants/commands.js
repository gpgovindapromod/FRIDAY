export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:5000';

export const DESKTOP_BP = 900;

export const HISTORY_CARDS = [
  { label: 'WEATHER', cmd: 'What is the weather?', pct: 82 },
  { label: 'FACTS', cmd: 'Tell me a fact', pct: 64 },
  { label: 'QUOTES', cmd: 'Give me a quote', pct: 75 },
  { label: 'ADVICE', cmd: 'Give me advice', pct: 50 },
  { label: 'STOCKS', cmd: 'Stock price of AAPL', pct: 88 },
  { label: 'CRYPTO', cmd: 'Crypto price of bitcoin', pct: 70 },
  { label: 'TIME', cmd: 'What is the current time?', pct: 95 },
  { label: 'MATH', cmd: 'Calculate 24 * 15', pct: 60 },
  { label: 'SYSTEM', cmd: 'System information', pct: 78 },
  { label: 'JOKES', cmd: 'Tell me a joke', pct: 90 },
];
