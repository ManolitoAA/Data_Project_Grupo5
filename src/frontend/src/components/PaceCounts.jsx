import TrafficLight from './TrafficLight.jsx'
import { PACES } from '../team.js'

// `selectedPace` is left out where the cards only lead to the list, so they are not announced as toggles.
export default function PaceCounts({ teachers, selectedPace, onSelect }) {
  return (
    <section className="counts" aria-label="Semáforo">
      {PACES.map((pace) => (
        <button
          key={pace}
          type="button"
          className="card count"
          aria-pressed={selectedPace === undefined ? undefined : selectedPace === pace}
          onClick={() => onSelect(pace)}
        >
          <span className={`count__number count__number--${pace}`}>{teachers.filter((teacher) => teacher.pace === pace).length}</span>
          <TrafficLight pace={pace} />
        </button>
      ))}
    </section>
  )
}
