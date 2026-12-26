import { useEffect, useState } from 'react'

// Decorative, hand-drawn style cricket doodles behind the page.
// Pure SVG + CSS: no images, no libraries. Hidden from screen readers and
// it never catches clicks (pointer-events: none in index.css).

function useReducedMotion() {
  const query = '(prefers-reduced-motion: reduce)'
  const [reduced, setReduced] = useState(() => !!window.matchMedia?.(query).matches)
  useEffect(() => {
    const mq = window.matchMedia?.(query)
    if (!mq) return
    const onChange = () => setReduced(mq.matches)
    mq.addEventListener?.('change', onChange)
    return () => mq.removeEventListener?.('change', onChange)
  }, [])
  return reduced
}

// A "pencil" line: drawn twice, the second copy slightly offset, like a quick sketch.
function Sk({ d, className = '' }) {
  return (
    <>
      <path className={`ink draw ${className}`} d={d} pathLength="1" />
      <path className={`ink ghost draw ${className}`} d={d} pathLength="1" transform="translate(1.6 1.1)" />
    </>
  )
}

function Ball({ r = 9 }) {
  return (
    <g className="ball">
      <circle className="ink ball-ink" r={r} />
      <circle className="ink ball-ink ghost" r={r} transform="translate(1 0.8)" />
      <g className="seam">
        <path className="ink ball-ink" d={`M${-r * 0.35} ${-r * 0.9} Q${r * 0.15} 0 ${-r * 0.35} ${r * 0.9}`} />
        <path className="ink ball-ink" d={`M${r * 0.15} ${-r * 0.95} Q${r * 0.65} 0 ${r * 0.15} ${r * 0.95}`} />
      </g>
    </g>
  )
}

const SWING_PATH = 'M300 265 Q210 190 126 205 Q205 120 320 -20'
const BOWLED_PATH = 'M-20 40 L105 196 L176 118'

export default function SketchBackdrop() {
  const reduced = useReducedMotion()

  return (
    <div className="sketch-backdrop" aria-hidden="true">
      <svg width="0" height="0" className="sketch-defs" focusable="false">
        <filter id="sketch-rough">
          <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" />
          <feDisplacementMap in="SourceGraphic" scale="3" />
        </filter>
      </svg>

      {/* Scene A: a bat swings and sends the ball out of the ground */}
      <svg className="scene scene-swing" viewBox="0 0 300 300" focusable="false">
        <Sk d="M20 286 Q150 278 290 288" className="ground" />
        <g className="bat">
          <Sk d="M106 36 L106 98 M114 36 L114 98 M104 50 L116 50 M104 62 L116 62 M104 74 L116 74" />
          <Sk d="M98 98 L122 98 L124 238 Q110 252 96 238 Z" />
          <Sk d="M110 112 L110 226" className="faint" />
        </g>
        <g className="speed-lines">
          <Sk d="M138 196 L162 188 M140 210 L168 206 M136 224 L158 226" />
        </g>
        {!reduced && (
          <g>
            <Ball r={9} />
            <animateMotion
              dur="3.2s"
              repeatCount="indefinite"
              path={SWING_PATH}
              keyTimes="0;0.52;0.85;1"
              keyPoints="0;0.42;1;1"
              calcMode="linear"
            />
            <animate
              attributeName="opacity"
              dur="3.2s"
              repeatCount="indefinite"
              values="0;1;1;0;0"
              keyTimes="0;0.06;0.78;0.85;1"
            />
          </g>
        )}
        {reduced && (
          <g transform="translate(150 200)">
            <Ball r={9} />
          </g>
        )}
      </svg>

      {/* Scene B: a ball bounces in and knocks the bails off */}
      <svg className="scene scene-stumps" viewBox="0 0 260 220" focusable="false">
        <Sk d="M10 204 Q130 198 250 206" className="ground" />
        <Sk d="M120 204 L240 204" className="faint" />
        <Sk d="M150 72 L150 202 M170 72 L170 202 M190 72 L190 202" />
        <g className="bail bail-left">
          <Sk d="M148 66 L171 66 L171 71 L148 71 Z" />
        </g>
        <g className="bail bail-right">
          <Sk d="M169 66 L192 66 L192 71 L169 71 Z" />
        </g>
        <path className="ink trail" d={BOWLED_PATH} />
        {!reduced && (
          <g>
            <Ball r={8} />
            <animateMotion
              dur="4s"
              repeatCount="indefinite"
              path={BOWLED_PATH}
              keyTimes="0;0.6;1"
              keyPoints="0;1;1"
              calcMode="linear"
            />
            <animate
              attributeName="opacity"
              dur="4s"
              repeatCount="indefinite"
              values="0;1;1;0;0"
              keyTimes="0;0.05;0.6;0.66;1"
            />
          </g>
        )}
      </svg>

      {/* A few loose doodles drifting around */}
      <svg className="scene doodle doodle-1" viewBox="-12 -12 24 24" focusable="false">
        <Ball r={9} />
      </svg>
      <svg className="scene doodle doodle-2" viewBox="-12 -12 24 24" focusable="false">
        <Ball r={9} />
      </svg>
    </div>
  )
}
