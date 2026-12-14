/** Logo Orbit: hành tinh violet + quỹ đạo nghiêng + vệ tinh nhỏ. Bản tĩnh ở assets/logo.svg. */
export function LogoMark({ size = 28 }: { size?: number }) {
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} aria-hidden="true">
      <defs>
        <linearGradient id="orbit-logo-planet" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#C4B5FD" />
          <stop offset="55%" stopColor="#8B5CF6" />
          <stop offset="100%" stopColor="#5B21B6" />
        </linearGradient>
      </defs>
      <ellipse cx="32" cy="32" rx="29" ry="11" fill="none" stroke="#A78BFA" strokeOpacity="0.45" strokeWidth="3" transform="rotate(-28 32 32)" />
      <circle cx="32" cy="32" r="16" fill="url(#orbit-logo-planet)" />
      <path d="M6.4 45.6 A29 11 -28 0 0 57.6 18.4" fill="none" stroke="#DDD6FE" strokeWidth="3" strokeLinecap="round" />
      <circle cx="53" cy="15.6" r="4.5" fill="#F5F3FF" />
    </svg>
  );
}
