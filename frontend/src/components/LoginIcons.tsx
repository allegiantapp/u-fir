// Line icons for the sign-in and help pages. Drawn here so the pages work offline.
type P = { size?: number; className?: string };

const line = { fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };

export function LogoMark({ size = 84 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 84 84" aria-hidden>
      <path d="M14 8h30l14 14v44a4 4 0 0 1-4 4H14a4 4 0 0 1-4-4V12a4 4 0 0 1 4-4z" fill="none" stroke="#1b2433" strokeWidth="4" strokeLinejoin="round" />
      <path d="M44 8v14h14" fill="none" stroke="#1b2433" strokeWidth="4" strokeLinejoin="round" />
      <path d="M20 32h26M20 42h22M20 52h14" stroke="#1b2433" strokeWidth="4" strokeLinecap="round" />
      <path d="M60 44l16 6v10c0 9-7 15-16 18-9-3-16-9-16-18V50z" fill="#8e2a1f" stroke="#fff" strokeWidth="3" strokeLinejoin="round" />
      <path d="M60 52l2.2 4.6 5 .6-3.7 3.4 1 5-4.5-2.5-4.5 2.5 1-5-3.7-3.4 5-.6z" fill="#fff" />
    </svg>
  );
}

export function DocPlus({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M13 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h6" />
      <path d="M13 3l5 5h-5z" />
      <path d="M7.5 10h6M7.5 13.5h4" />
      <path d="M18 14v7M14.5 17.5h7" />
    </svg>
  );
}

export function DocFir({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden>
      <g {...line}>
        <path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h2" />
        <path d="M14 3l5 5h-5z" />
        <path d="M7.5 9.5h6M7.5 13h3" />
        <path d="M19 8v6" />
      </g>
      <rect x="9" y="15" width="13" height="7.5" rx="1.4" fill="currentColor" />
      <text x="15.5" y="20.9" textAnchor="middle" fontSize="5.4" fontWeight="700" fill="#fff" fontFamily="Public Sans, Segoe UI, sans-serif">FIR</text>
    </svg>
  );
}

export function Docs({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M8 6V4.5A1.5 1.5 0 0 1 9.5 3H16l4 4v11.5a1.5 1.5 0 0 1-1.5 1.5H17" />
      <path d="M16 3v4h4" />
      <path d="M12 6H5.5A1.5 1.5 0 0 0 4 7.5v13A1.5 1.5 0 0 0 5.5 22h10a1.5 1.5 0 0 0 1.5-1.5V11z" />
      <path d="M12 6v5h5" />
      <path d="M7 14h7M7 17.5h7" />
    </svg>
  );
}

export function Bars({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <rect x="4" y="12" width="4" height="8" rx="0.8" />
      <rect x="10" y="7" width="4" height="13" rx="0.8" />
      <rect x="16" y="3.5" width="4" height="16.5" rx="0.8" />
      <path d="M2.5 21.5h19" />
    </svg>
  );
}

export function Cap({ size = 26 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M3.5 10.5C5 7 8.5 5.5 12 5.5s7 1.5 8.5 5" />
      <path d="M3.5 10.5c2.5 1.4 5.3 2 8.5 2s6-.6 8.5-2" />
      <path d="M4.5 12.5v1.2c2.3 1.3 4.8 1.9 7.5 1.9s5.2-.6 7.5-1.9v-1.2" />
      <path d="M2.5 15.5c2 2.2 5.6 3.3 9.5 3.3s7.5-1.1 9.5-3.3" />
      <circle cx="12" cy="9" r="1.4" />
    </svg>
  );
}

export function Person({ size = 26 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <circle cx="12" cy="7.5" r="3.8" />
      <path d="M4.5 21v-1.5c0-3.3 3.4-5.5 7.5-5.5s7.5 2.2 7.5 5.5V21z" />
    </svg>
  );
}

export function Building({ size = 26 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M7 21V5.5L12 3l5 2.5V21" />
      <path d="M3 21V10h4M17 10h4v11" />
      <path d="M2 21h20" />
      <path d="M10 8h.01M14 8h.01M10 11.5h.01M14 11.5h.01M10 15h.01M14 15h.01M5 13.5h.01M5 17h.01M19 13.5h.01M19 17h.01" strokeWidth="2.2" />
      <path d="M11 21v-3h2v3" />
    </svg>
  );
}

export function Pillars({ size = 26 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M2.5 8.5L12 3l9.5 5.5z" />
      <path d="M3.5 8.5h17" />
      <path d="M5.5 11v7M9.8 11v7M14.2 11v7M18.5 11v7" />
      <path d="M3.5 18.5h17M2.5 21h19" />
    </svg>
  );
}

export function Database({ size = 34 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <ellipse cx="12" cy="5.5" rx="7.5" ry="2.8" />
      <path d="M4.5 5.5v13c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8v-13" />
      <path d="M4.5 10c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8M4.5 14.3c0 1.6 3.4 2.8 7.5 2.8s7.5-1.2 7.5-2.8" />
    </svg>
  );
}

export function Chevron({ size = 18 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line} strokeWidth={2}>
      <path d="M9 5l7 7-7 7" />
    </svg>
  );
}

export function Question({ size = 22 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <circle cx="12" cy="12" r="9.5" />
      <path d="M9.4 9.3a2.7 2.7 0 0 1 5.2 1c0 1.8-2.6 2.3-2.6 4" />
      <path d="M12 17.4h.01" strokeWidth="2.4" />
    </svg>
  );
}

export function ArrowLeft({ size = 18 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line} strokeWidth={2}>
      <path d="M19 12H5M11 6l-6 6 6 6" />
    </svg>
  );
}

export function Bottle({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M10 2.5h4M10.5 2.5v4.2c0 .6-.3 1.1-.8 1.5C8.6 9 8 10.2 8 11.6V20a1.5 1.5 0 0 0 1.5 1.5h5A1.5 1.5 0 0 0 16 20v-8.4c0-1.4-.6-2.6-1.7-3.4-.5-.4-.8-.9-.8-1.5V2.5" />
      <path d="M8 13h8M8 17.5h8" />
    </svg>
  );
}

export function Calendar({ size = 18 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <rect x="3.5" y="5" width="17" height="15.5" rx="2" />
      <path d="M3.5 10h17M8 3v4M16 3v4" />
      <path d="M7.5 13.5h.01M12 13.5h.01M16.5 13.5h.01M7.5 17h.01M12 17h.01" strokeWidth="2.2" />
    </svg>
  );
}

export function DocLines({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <path d="M14 3H6.5A2.5 2.5 0 0 0 4 5.5v13A2.5 2.5 0 0 0 6.5 21h11a2.5 2.5 0 0 0 2.5-2.5V9z" />
      <path d="M14 3v6h6" />
      <path d="M8 12.5h8M8 16h8M8 9h3" />
    </svg>
  );
}

export function People({ size = 30 }: P) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden {...line}>
      <circle cx="12" cy="7.5" r="3.2" />
      <path d="M5.5 20v-1.3c0-2.8 2.9-4.7 6.5-4.7s6.5 1.9 6.5 4.7V20z" />
      <circle cx="5.2" cy="9.2" r="2.2" />
      <path d="M1.8 18.5v-.8c0-1.9 1.5-3.3 3.6-3.5" />
      <circle cx="18.8" cy="9.2" r="2.2" />
      <path d="M22.2 18.5v-.8c0-1.9-1.5-3.3-3.6-3.5" />
    </svg>
  );
}
