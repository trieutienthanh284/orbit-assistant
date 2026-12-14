import { useId } from "react";
import { BotIcon } from "./BotIcon";

type Props = {
  planet: string;
  color: string;
  icon?: string;
  size?: number;
  badge?: boolean;
  title?: string;
};

/** Avatar hành tinh phẳng, tối giản, tự vẽ (spec mục 3). Badge góc dưới = icon chức năng. */
export function PlanetAvatar({ planet, color, icon, size = 36, badge = true, title }: Props) {
  const badgeSize = Math.max(16, Math.round(size * 0.5));
  return (
    <span
      className="relative inline-flex shrink-0"
      style={{ width: size, height: size }}
      title={title}
      data-planet={planet}
    >
      <svg viewBox="0 0 40 40" width={size} height={size} aria-hidden="true">
        <Planet kind={planet} color={color} />
      </svg>
      {badge && icon && (
        <span
          className="absolute -right-1.5 -bottom-1 grid place-items-center rounded-full border-2"
          style={{
            width: badgeSize,
            height: badgeSize,
            background: "var(--surface)",
            borderColor: "var(--sidebar)",
            color,
          }}
        >
          <BotIcon name={icon} size={Math.round(badgeSize * 0.66)} strokeWidth={2.5} />
        </span>
      )}
    </span>
  );
}

function Planet({ kind, color }: { kind: string; color: string }) {
  const uid = useId().replace(/:/g, "");
  const clip = `clip-${uid}`;
  const shade = `shade-${uid}`;
  const defs = (
    <defs>
      <clipPath id={clip}>
        <circle cx="20" cy="20" r={kind === "saturn" ? 12.5 : 15} />
      </clipPath>
      <radialGradient id={shade} cx="35%" cy="30%" r="80%">
        <stop offset="0%" stopColor="#fff" stopOpacity="0.22" />
        <stop offset="60%" stopColor="#fff" stopOpacity="0" />
        <stop offset="100%" stopColor="#000" stopOpacity="0.28" />
      </radialGradient>
    </defs>
  );
  const gloss = <circle cx="20" cy="20" r="15" fill={`url(#${shade})`} />;

  switch (kind) {
    case "mercury":
      return (
        <g>
          {defs}
          <circle cx="20" cy="20" r="15" fill="#9CA3AF" />
          <g clipPath={`url(#${clip})`} fill="#6B7280">
            <circle cx="14" cy="15" r="3.6" />
            <circle cx="25" cy="12" r="2" />
            <circle cx="24" cy="24" r="4.4" />
            <circle cx="13" cy="26" r="2.2" />
            <circle cx="31" cy="19" r="1.6" />
            <circle cx="18" cy="33" r="2.6" />
          </g>
          <g clipPath={`url(#${clip})`} fill="#D1D5DB" opacity="0.55">
            <circle cx="13.2" cy="14.2" r="1.2" />
            <circle cx="23" cy="22.6" r="1.4" />
          </g>
          {gloss}
        </g>
      );
    case "terra":
      return (
        <g>
          {defs}
          <circle cx="20" cy="20" r="15" fill="#2563EB" />
          <g clipPath={`url(#${clip})`}>
            <path d="M8 12c4-3 9-2 11 1s-1 6 2 8 2 6-2 7-8-1-10-4-5-9-1-12z" fill="#22C55E" />
            <path d="M24 8c3 0 7 2 9 5s-1 5-4 4-6-2-6-5 0-4 1-4z" fill="#16A34A" />
            <path d="M27 24c3-1 6 1 6 4s-3 5-6 4-3-7 0-8z" fill="#22C55E" />
            <path d="M5 21c6-2 12 0 18-1s10-3 14-2" stroke="#fff" strokeOpacity="0.55" strokeWidth="1.6" fill="none" strokeLinecap="round" />
          </g>
          {gloss}
        </g>
      );
    case "saturn":
      return (
        <g>
          {defs}
          {/* nửa sau vành đai */}
          <ellipse cx="20" cy="21" rx="19" ry="5.2" fill="none" stroke="#CA8A04" strokeWidth="2.4" transform="rotate(-18 20 21)" opacity="0.65" />
          <circle cx="20" cy="20" r="12.5" fill="#EAB308" />
          <g clipPath={`url(#${clip})`}>
            <rect x="0" y="13" width="40" height="2.4" fill="#FDE047" opacity="0.7" />
            <rect x="0" y="24" width="40" height="2" fill="#CA8A04" opacity="0.6" />
          </g>
          <circle cx="20" cy="20" r="12.5" fill={`url(#${shade})`} />
          {/* nửa trước vành đai */}
          <path d="M1.9 26.9 A19 5.2 -18 0 0 38.1 15.1" fill="none" stroke="#FDE68A" strokeWidth="2.4" strokeLinecap="round" />
        </g>
      );
    case "venus":
      return (
        <g>
          {defs}
          <circle cx="20" cy="20" r="15" fill="#F9A8D4" />
          <g clipPath={`url(#${clip})`} fill="none" strokeLinecap="round">
            <path d="M4 14c6-3 12 2 18 0s10-4 14-2" stroke="#FBCFE8" strokeWidth="2.6" />
            <path d="M4 21c7 2 12-2 18 0s9 3 14 1" stroke="#F472B6" strokeWidth="2" opacity="0.7" />
            <path d="M6 28c5-2 10 1 15 0s8-2 12-1" stroke="#FBCFE8" strokeWidth="2.2" />
          </g>
          {gloss}
        </g>
      );
    case "jupiter":
      return (
        <g>
          {defs}
          <circle cx="20" cy="20" r="15" fill="#FDBA74" />
          <g clipPath={`url(#${clip})`}>
            <rect x="0" y="8" width="40" height="3.2" fill="#C2410C" opacity="0.75" />
            <rect x="0" y="13.5" width="40" height="2.6" fill="#FED7AA" />
            <rect x="0" y="18" width="40" height="3.4" fill="#EA580C" opacity="0.85" />
            <rect x="0" y="23.6" width="40" height="2.4" fill="#FED7AA" />
            <rect x="0" y="27.8" width="40" height="3" fill="#C2410C" opacity="0.7" />
            <ellipse cx="25.5" cy="25" rx="3.6" ry="2.2" fill="#B91C1C" />
          </g>
          {gloss}
        </g>
      );
    default:
      return (
        <g>
          {defs}
          <circle cx="20" cy="20" r="15" fill={color} />
          <g clipPath={`url(#${clip})`} fill="#fff" opacity="0.25">
            <rect x="0" y="15" width="40" height="2.6" />
            <rect x="0" y="23" width="40" height="2" />
          </g>
          {gloss}
        </g>
      );
  }
}
