// Логотип: лаймовая пиала с паром на тёмно-зелёном квадрате
export default function Logo({ size = 32 }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 64 64" className="logo">
      <rect width="64" height="64" rx="16" fill="#0a2a1b" />
      <g fill="none" stroke="#c6f432" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 30h40c0 11-9 18-20 18S12 41 12 30z" />
        <path d="M24 54h16" />
        <path d="M26 22c0-3 3-4 3-7M36 22c0-3 3-4 3-7" />
      </g>
    </svg>
  )
}
