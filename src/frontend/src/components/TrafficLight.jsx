const PACE_LABELS = { on_track: 'Normal', slow: 'Más lento', stalled: 'Parado' }

// Without a pace the phase has too few finished cases to compare (ADR-008).
export default function TrafficLight({ pace }) {
  return (
    <span className={`traffic traffic--${pace ?? 'unknown'}`}>
      <span className="traffic__dot" aria-hidden="true" />
      {PACE_LABELS[pace] ?? 'Sin histórico'}
    </span>
  )
}
