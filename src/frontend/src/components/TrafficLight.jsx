const PACE_LABELS = { on_track: 'Normal', slow: 'Más lento', stalled: 'Parado' }

export default function TrafficLight({ pace }) {
  return (
    <span className={`traffic traffic--${pace}`}>
      <span className="traffic__dot" aria-hidden="true" />
      {PACE_LABELS[pace]}
    </span>
  )
}
