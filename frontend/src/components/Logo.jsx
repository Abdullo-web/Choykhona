// Логотип «пиала» с цветком хлопка
export default function Logo({ size = 32 }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 64 64" className="logo">
      <circle cx="32" cy="32" r="31" fill="#ffffff" stroke="#c39a2f" strokeWidth="2" />
      <path d="M12 26h40c0 13-9 22-20 22S12 39 12 26z" fill="#ffffff" stroke="#1b3a8c" strokeWidth="3" />
      <path d="M11 26h42" stroke="#c39a2f" strokeWidth="3.5" strokeLinecap="round" />
      <g fill="none" stroke="#1b3a8c" strokeWidth="1.6">
        <circle cx="32" cy="33.5" r="3" />
        <circle cx="35.4" cy="36.9" r="3" />
        <circle cx="32" cy="40.3" r="3" />
        <circle cx="28.6" cy="36.9" r="3" />
      </g>
      <circle cx="32" cy="36.9" r="1.7" fill="#c39a2f" />
    </svg>
  )
}
