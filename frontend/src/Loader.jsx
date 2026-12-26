import { useEffect, useState } from 'react'
import { SCENE_MS, nextScene } from './loader'
import { StumpsScene, SwingScene } from './SketchScenes'
import useReducedMotion from './useReducedMotion'

// Loading animation: the sketched bat-hits-ball scene and the ball-hits-stumps scene
// take turns, one full loop each. The text label is what screen readers announce;
// the drawing itself is hidden from them.
export default function Loader({ label = 'Loading…', size = 'large' }) {
  const reduced = useReducedMotion()
  const [scene, setScene] = useState('swing')

  useEffect(() => {
    if (reduced) return // no motion wanted: keep one still picture
    const t = setTimeout(() => setScene(nextScene), SCENE_MS[scene])
    return () => clearTimeout(t)
  }, [scene, reduced])

  // key={scene} mounts a fresh SVG on every switch, so its animations start from the beginning.
  const Scene = scene === 'swing' ? SwingScene : StumpsScene
  return (
    <div className={`loader loader-${size}`} role="status">
      <div className="loader-art">
        <Scene key={scene} reduced={reduced} className={`loader-scene loader-${scene}`} />
      </div>
      <span className="loader-label">{label}</span>
    </div>
  )
}
