const PACE_LABELS = { on_track: 'Normal', slow: 'Más lento', stalled: 'Parado' }

// No pace: she has no pending task with enough history to compare (ADR-012).
export default function TrafficLight({ pace }) {
  return (
    <span className={`traffic traffic--${pace ?? 'unknown'}`}>
      <span className="traffic__dot" aria-hidden="true" />
      {PACE_LABELS[pace] ?? 'Sin semáforo'}
    </span>
  )
}
