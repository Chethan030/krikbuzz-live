import { Ball, SketchFilter, StumpsScene, SwingScene } from './SketchScenes'
import useReducedMotion from './useReducedMotion'

// Decorative, hand-drawn style cricket doodles behind the page.
// Hidden from screen readers and it never catches clicks (pointer-events: none in index.css).

export default function SketchBackdrop() {
  const reduced = useReducedMotion()

  return (
    <div className="sketch-backdrop" aria-hidden="true">
      <SketchFilter />

      {/* Scene A: a bat swings and sends the ball out of the ground */}
      <SwingScene reduced={reduced} className="scene scene-swing" />

      {/* Scene B: a ball bounces in and knocks the bails off */}
      <StumpsScene reduced={reduced} className="scene scene-stumps" />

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
