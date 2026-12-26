// Timing for the loading animation: the two sketch scenes take turns.
// Each scene stays on screen for exactly one loop of its own animation,
// so the switch always happens right after the ball has finished its trip.

export const SCENES = ['swing', 'stumps']

// Loop length of each scene in ms. Must match the SMIL dur and CSS animation
// durations in SketchScenes.jsx / index.css (3.2s bat swing, 4s bowled).
export const SCENE_MS = { swing: 3200, stumps: 4000 }

export function nextScene(current) {
  const i = SCENES.indexOf(current)
  return SCENES[(i + 1) % SCENES.length]
}
