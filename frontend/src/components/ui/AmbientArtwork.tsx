import { useId } from 'react'

export type EmptyIllustration = 'projects' | 'milestones' | 'reports' | 'neural'

export function WorkspaceAmbientBackdrop() {
  const uid = useId().replace(/:/g, '')

  return (
    <div className="ax-ambient-stage" aria-hidden="true">
      <div className="ax-ambient-wash" />

      {/* Upper-right sculpted 3D liquid ribbon & curved light trails */}
      <svg
        className="ax-ambient-svg ax-ambient-svg-tr"
        viewBox="0 0 720 480"
        fill="none"
        aria-hidden="true"
        focusable="false"
      >
        <defs>
          <linearGradient id={`${uid}-tr-ribbon`} x1="110" y1="20" x2="700" y2="270" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-accent)" stopOpacity="0.28" />
            <stop offset="52%" stopColor="var(--ax-secondary)" stopOpacity="0.24" />
            <stop offset="100%" stopColor="var(--ax-ai)" stopOpacity="0.2" />
          </linearGradient>
          <linearGradient id={`${uid}-tr-crest`} x1="210" y1="15" x2="705" y2="325" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-ai)" stopOpacity="0.34" />
            <stop offset="55%" stopColor="var(--ax-teal)" stopOpacity="0.26" />
            <stop offset="100%" stopColor="var(--ax-accent)" stopOpacity="0.16" />
          </linearGradient>
          <linearGradient id={`${uid}-tr-trail`} x1="130" y1="65" x2="710" y2="295" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-accent-strong)" stopOpacity="0" />
            <stop offset="28%" stopColor="var(--ax-accent-strong)" stopOpacity="0.85" />
            <stop offset="62%" stopColor="var(--ax-secondary)" stopOpacity="0.8" />
            <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0" />
          </linearGradient>
          <linearGradient id={`${uid}-tr-trail2`} x1="230" y1="12" x2="690" y2="245" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-ai)" stopOpacity="0" />
            <stop offset="38%" stopColor="var(--ax-ai)" stopOpacity="0.75" />
            <stop offset="76%" stopColor="var(--ax-teal)" stopOpacity="0.7" />
            <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0" />
          </linearGradient>
          <radialGradient id={`${uid}-orb-v`} cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor="var(--ax-accent-strong)" stopOpacity="0.95" />
            <stop offset="60%" stopColor="var(--ax-accent)" stopOpacity="0.55" />
            <stop offset="100%" stopColor="var(--ax-secondary)" stopOpacity="0.08" />
          </radialGradient>
          <radialGradient id={`${uid}-orb-b`} cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor="var(--ax-ai)" stopOpacity="0.95" />
            <stop offset="65%" stopColor="var(--ax-teal)" stopOpacity="0.5" />
            <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0.05" />
          </radialGradient>
        </defs>

        <g className="ax-liquid-drift">
          {/* Sculpted back liquid volume */}
          <path
            d="M112 -18 C228 84, 246 212, 384 220 C514 228, 578 124, 738 176 L738 -18 Z"
            fill={`url(#${uid}-tr-ribbon)`}
          />
          {/* Interwoven translucent 3D crest fold */}
          <path
            d="M214 6 C308 134, 396 92, 476 184 C554 274, 636 242, 738 322 C628 294, 540 302, 450 220 C354 134, 278 178, 214 6 Z"
            fill={`url(#${uid}-tr-crest)`}
          />
          {/* Curved luminous light trails */}
          <path
            d="M132 58 C236 164, 318 118, 424 198 C524 274, 616 238, 712 292"
            stroke={`url(#${uid}-tr-trail)`}
            strokeWidth="1.7"
            strokeLinecap="round"
          />
          <path
            d="M236 12 C324 114, 410 72, 496 154 C568 222, 638 196, 704 236"
            stroke={`url(#${uid}-tr-trail2)`}
            strokeWidth="1.25"
            strokeLinecap="round"
          />
        </g>

        {/* Sparse sculpted orbs & ambient particles */}
        <circle cx="426" cy="198" r="6" fill={`url(#${uid}-orb-v)`} className="ax-liquid-pulse" />
        <circle cx="566" cy="184" r="4" fill={`url(#${uid}-orb-b)`} />
        <circle cx="298" cy="134" r="2.8" fill="var(--ax-secondary)" opacity="0.72" />
        <circle cx="502" cy="112" r="2.2" fill="var(--ax-ai)" opacity="0.68" />
        <circle cx="628" cy="242" r="2.6" fill="var(--ax-teal)" opacity="0.75" />
      </svg>

      {/* Bottom-left fluid wave & light arc */}
      <svg
        className="ax-ambient-svg ax-ambient-svg-bl"
        viewBox="0 0 480 340"
        fill="none"
        aria-hidden="true"
        focusable="false"
      >
        <defs>
          <linearGradient id={`${uid}-bl-wave`} x1="0" y1="320" x2="420" y2="120" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-teal)" stopOpacity="0.28" />
            <stop offset="55%" stopColor="var(--ax-ai)" stopOpacity="0.2" />
            <stop offset="100%" stopColor="var(--ax-accent)" stopOpacity="0.06" />
          </linearGradient>
          <linearGradient id={`${uid}-bl-trail`} x1="10" y1="260" x2="430" y2="120" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-teal)" stopOpacity="0" />
            <stop offset="35%" stopColor="var(--ax-teal)" stopOpacity="0.8" />
            <stop offset="72%" stopColor="var(--ax-secondary)" stopOpacity="0.72" />
            <stop offset="100%" stopColor="var(--ax-accent)" stopOpacity="0" />
          </linearGradient>
        </defs>

        <g className="ax-liquid-drift-slow">
          <path
            d="M-24 252 C74 176, 166 238, 258 168 C338 106, 390 156, 464 114 L464 356 L-24 356 Z"
            fill={`url(#${uid}-bl-wave)`}
          />
          <path
            d="M8 238 C98 164, 178 220, 272 152 C346 98, 404 140, 444 116"
            stroke={`url(#${uid}-bl-trail)`}
            strokeWidth="1.5"
            strokeLinecap="round"
          />
        </g>

        <circle cx="192" cy="192" r="4.5" fill="var(--ax-teal)" opacity="0.65" />
        <circle cx="308" cy="134" r="2.6" fill="var(--ax-secondary)" opacity="0.68" />
        <circle cx="104" cy="196" r="2.2" fill="var(--ax-ai)" opacity="0.65" />
      </svg>
    </div>
  )
}

export function StudioNeuralArtwork() {
  const uid = useId().replace(/:/g, '')

  return (
    <div className="ax-studio-art" aria-hidden="true">
      <svg
        className="ax-studio-svg"
        viewBox="0 0 520 340"
        fill="none"
        aria-hidden="true"
        focusable="false"
      >
        <defs>
          <linearGradient id={`${uid}-st-main`} x1="90" y1="320" x2="500" y2="25" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-accent)" stopOpacity="0.46" />
            <stop offset="48%" stopColor="var(--ax-secondary)" stopOpacity="0.44" />
            <stop offset="100%" stopColor="var(--ax-ai)" stopOpacity="0.4" />
          </linearGradient>
          <linearGradient id={`${uid}-st-fold`} x1="150" y1="295" x2="515" y2="45" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-teal)" stopOpacity="0.42" />
            <stop offset="55%" stopColor="var(--ax-ai)" stopOpacity="0.38" />
            <stop offset="100%" stopColor="var(--ax-accent-strong)" stopOpacity="0.3" />
          </linearGradient>
          <linearGradient id={`${uid}-st-core`} x1="255" y1="70" x2="435" y2="250" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-secondary)" stopOpacity="0.36" />
            <stop offset="60%" stopColor="var(--ax-accent)" stopOpacity="0.3" />
            <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0.22" />
          </linearGradient>
          <linearGradient id={`${uid}-st-trail1`} x1="80" y1="315" x2="505" y2="35" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-accent-strong)" stopOpacity="0" />
            <stop offset="28%" stopColor="var(--ax-accent-strong)" stopOpacity="0.95" />
            <stop offset="64%" stopColor="var(--ax-secondary)" stopOpacity="0.9" />
            <stop offset="100%" stopColor="var(--ax-ai)" stopOpacity="0.85" />
          </linearGradient>
          <linearGradient id={`${uid}-st-trail2`} x1="130" y1="280" x2="515" y2="75" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--ax-teal)" stopOpacity="0" />
            <stop offset="32%" stopColor="var(--ax-teal)" stopOpacity="0.9" />
            <stop offset="72%" stopColor="var(--ax-ai)" stopOpacity="0.85" />
            <stop offset="100%" stopColor="var(--ax-accent-strong)" stopOpacity="0" />
          </linearGradient>
          <radialGradient id={`${uid}-st-sphere1`} cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor="white" stopOpacity="0.88" />
            <stop offset="38%" stopColor="var(--ax-accent-strong)" stopOpacity="0.92" />
            <stop offset="100%" stopColor="var(--ax-secondary)" stopOpacity="0.22" />
          </radialGradient>
          <radialGradient id={`${uid}-st-sphere2`} cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor="white" stopOpacity="0.82" />
            <stop offset="42%" stopColor="var(--ax-ai)" stopOpacity="0.9" />
            <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0.2" />
          </radialGradient>
        </defs>

        <g className="ax-liquid-drift">
          {/* Primary sculpted 3D double-twist liquid ribbon */}
          <path
            d="M84 328 C134 202, 224 238, 286 144 C344 54, 434 92, 504 14 L536 38 C468 134, 376 114, 314 206 C252 296, 158 264, 108 342 Z"
            fill={`url(#${uid}-st-main)`}
          />
          {/* Translucent fluid wave lobe */}
          <path
            d="M238 132 C292 64, 386 76, 432 146 C474 210, 412 288, 336 258 C272 232, 294 162, 238 132 Z"
            fill={`url(#${uid}-st-core)`}
          />
          {/* Interwoven counter-flowing teal-blue liquid ribbon */}
          <path
            d="M148 296 C216 176, 308 220, 374 132 C424 64, 476 80, 526 36 C486 106, 430 108, 380 176 C318 258, 224 226, 166 308 Z"
            fill={`url(#${uid}-st-fold)`}
          />

          {/* Flowing luminous neon light trails */}
          <path
            d="M78 318 C142 204, 226 234, 294 144 C354 66, 434 94, 508 22"
            stroke={`url(#${uid}-st-trail1)`}
            strokeWidth="2"
            strokeLinecap="round"
          />
          <path
            d="M128 282 C204 176, 296 218, 368 136 C424 72, 474 88, 518 46"
            stroke={`url(#${uid}-st-trail2)`}
            strokeWidth="1.6"
            strokeLinecap="round"
          />
          <path
            d="M214 252 C276 232, 306 164, 356 144 C402 126, 444 164, 494 128"
            stroke={`url(#${uid}-st-trail1)`}
            strokeWidth="1.1"
            strokeLinecap="round"
            opacity="0.7"
          />
        </g>

        {/* Sparse 3D shaded spheres & glowing particles */}
        <circle cx="348" cy="148" r="10.5" fill={`url(#${uid}-st-sphere1)`} className="ax-liquid-pulse" />
        <circle cx="266" cy="196" r="6.5" fill={`url(#${uid}-st-sphere2)`} />
        <circle cx="422" cy="108" r="5" fill={`url(#${uid}-st-sphere1)`} />
        <circle cx="388" cy="216" r="3" fill="var(--ax-teal)" opacity="0.8" />
        <circle cx="298" cy="98" r="2.4" fill="var(--ax-secondary)" opacity="0.82" />
        <circle cx="196" cy="232" r="2.2" fill="var(--ax-ai)" opacity="0.78" />
        <circle cx="464" cy="158" r="2.4" fill="var(--ax-gold)" opacity="0.78" />
      </svg>
    </div>
  )
}

export function EmptyStateArtwork({ variant }: { variant: EmptyIllustration }) {
  const uid = useId().replace(/:/g, '')

  return (
    <div className="ax-empty-art" aria-hidden="true">
      {variant === 'projects' && (
        <svg viewBox="0 0 180 112" fill="none" aria-hidden="true" focusable="false">
          <defs>
            <linearGradient id={`${uid}-ep-a`} x1="20" y1="90" x2="155" y2="20" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="var(--ax-accent)" stopOpacity="0.45" />
              <stop offset="55%" stopColor="var(--ax-secondary)" stopOpacity="0.4" />
              <stop offset="100%" stopColor="var(--ax-ai)" stopOpacity="0.35" />
            </linearGradient>
            <linearGradient id={`${uid}-ep-b`} x1="30" y1="25" x2="150" y2="85" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="var(--ax-teal)" stopOpacity="0.42" />
              <stop offset="100%" stopColor="var(--ax-ai)" stopOpacity="0.28" />
            </linearGradient>
          </defs>
          <path
            d="M28 74 C44 34, 86 24, 114 48 C138 68, 156 42, 162 24 C156 58, 134 88, 102 68 C74 50, 48 64, 28 74 Z"
            fill={`url(#${uid}-ep-a)`}
          />
          <path
            d="M24 54 C52 84, 92 88, 122 54 C138 36, 152 36, 160 46"
            stroke={`url(#${uid}-ep-b)`}
            strokeWidth="1.8"
            strokeLinecap="round"
          />
          <path
            d="M26 70 C50 38, 86 30, 116 54 C136 70, 152 48, 160 30"
            stroke="var(--ax-accent-strong)"
            strokeWidth="1.35"
            strokeLinecap="round"
            opacity="0.85"
          />
          <circle cx="88" cy="44" r="5" fill="var(--ax-accent-strong)" opacity="0.85" />
          <circle cx="132" cy="56" r="3.5" fill="var(--ax-teal)" opacity="0.85" />
          <circle cx="46" cy="60" r="2.5" fill="var(--ax-secondary)" opacity="0.8" />
        </svg>
      )}

      {variant === 'milestones' && (
        <svg viewBox="0 0 180 112" fill="none" aria-hidden="true" focusable="false">
          <defs>
            <linearGradient id={`${uid}-em-w`} x1="20" y1="80" x2="164" y2="30" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="var(--ax-teal)" stopOpacity="0.38" />
              <stop offset="50%" stopColor="var(--ax-accent)" stopOpacity="0.35" />
              <stop offset="100%" stopColor="var(--ax-gold)" stopOpacity="0.38" />
            </linearGradient>
          </defs>
          <path
            d="M20 78 C54 78, 66 36, 98 42 C126 48, 134 26, 162 28 C142 46, 128 74, 96 66 C64 58, 46 86, 20 78 Z"
            fill={`url(#${uid}-em-w)`}
          />
          <path
            d="M22 76 C56 72, 68 38, 98 42 C128 46, 138 26, 160 28"
            stroke="var(--ax-teal)"
            strokeWidth="1.6"
            strokeLinecap="round"
          />
          <circle cx="52" cy="64" r="3.8" fill="var(--ax-teal)" opacity="0.85" />
          <circle cx="96" cy="42" r="4.5" fill="var(--ax-accent-strong)" opacity="0.9" />
          <circle cx="144" cy="30" r="5.5" fill="var(--ax-gold)" opacity="0.9" />
          <circle cx="118" cy="60" r="2.2" fill="var(--ax-secondary)" opacity="0.75" />
        </svg>
      )}

      {variant === 'reports' && (
        <svg viewBox="0 0 180 112" fill="none" aria-hidden="true" focusable="false">
          <defs>
            <linearGradient id={`${uid}-er-w1`} x1="20" y1="90" x2="160" y2="25" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="var(--ax-accent)" stopOpacity="0.34" />
              <stop offset="55%" stopColor="var(--ax-secondary)" stopOpacity="0.32" />
              <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0.28" />
            </linearGradient>
            <linearGradient id={`${uid}-er-w2`} x1="25" y1="84" x2="160" y2="38" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="var(--ax-ai)" stopOpacity="0.3" />
              <stop offset="100%" stopColor="var(--ax-teal)" stopOpacity="0.35" />
            </linearGradient>
          </defs>
          <path
            d="M20 84 C52 72, 72 44, 104 54 C130 62, 142 30, 164 26 L164 88 C134 92, 68 94, 20 84 Z"
            fill={`url(#${uid}-er-w1)`}
          />
          <path
            d="M24 82 C58 84, 78 56, 110 62 C136 68, 146 42, 162 40 L162 88 L24 88 Z"
            fill={`url(#${uid}-er-w2)`}
          />
          <path
            d="M22 82 C54 70, 74 44, 104 54 C130 62, 142 30, 162 26"
            stroke="var(--ax-secondary)"
            strokeWidth="1.65"
            strokeLinecap="round"
          />
          <circle cx="104" cy="54" r="3.5" fill="var(--ax-teal)" opacity="0.88" />
          <circle cx="154" cy="28" r="4.5" fill="var(--ax-secondary)" opacity="0.9" />
          <circle cx="64" cy="60" r="2.2" fill="var(--ax-ai)" opacity="0.78" />
        </svg>
      )}

      {variant === 'neural' && (
        <svg viewBox="0 0 180 112" fill="none" aria-hidden="true" focusable="false">
          <defs>
            <linearGradient id={`${uid}-en-a`} x1="20" y1="30" x2="160" y2="85" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="var(--ax-ai)" stopOpacity="0.4" />
              <stop offset="50%" stopColor="var(--ax-accent)" stopOpacity="0.4" />
              <stop offset="100%" stopColor="var(--ax-secondary)" stopOpacity="0.35" />
            </linearGradient>
          </defs>
          <path
            d="M24 62 C52 24, 88 26, 106 56 C124 86, 148 80, 160 48 C142 86, 114 96, 94 64 C74 32, 46 38, 24 62 Z"
            fill={`url(#${uid}-en-a)`}
          />
          <path
            d="M24 58 C54 26, 86 30, 104 58 C122 86, 148 76, 160 44"
            stroke="var(--ax-ai)"
            strokeWidth="1.6"
            strokeLinecap="round"
          />
          <path
            d="M28 74 C56 84, 84 44, 110 38 C134 32, 146 54, 158 62"
            stroke="var(--ax-teal)"
            strokeWidth="1.35"
            strokeLinecap="round"
            opacity="0.85"
          />
          <circle cx="96" cy="54" r="5" fill="var(--ax-accent-strong)" opacity="0.9" />
          <circle cx="48" cy="44" r="3.2" fill="var(--ax-ai)" opacity="0.85" />
          <circle cx="142" cy="64" r="3.4" fill="var(--ax-secondary)" opacity="0.85" />
          <circle cx="116" cy="38" r="2.5" fill="var(--ax-teal)" opacity="0.82" />
        </svg>
      )}
    </div>
  )
}
