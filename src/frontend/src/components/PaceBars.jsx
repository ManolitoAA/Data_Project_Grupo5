const PACES = [
  { pace: 'on_track', label: 'Normal', one: 'normal', many: 'normal' },
  { pace: 'slow', label: 'Más lento', one: 'más lento', many: 'más lento' },
  { pace: 'stalled', label: 'Parado', one: 'parado', many: 'parado' },
]

function countText(count, { one, many }) {
  return `${count} ${count === 1 ? one : many}`
}

function totalOf(row) {
  return PACES.reduce((sum, { pace }) => sum + row[pace], 0)
}

function Row({ row, maxTotal, onSelectRow, onSelectSegment }) {
  const total = totalOf(row)
  return (
    <li className="pace-bars__row">
      {onSelectRow
        ? <button type="button" className="pace-bars__label pace-bars__label--button" onClick={() => onSelectRow(row)}>{row.label}</button>
        : <span className="pace-bars__label">{row.label}</span>}
      <span className="pace-bars__bar" style={{ width: `${(total / maxTotal) * 100}%` }}>
        {PACES.filter(({ pace }) => row[pace] > 0).map((item) => {
          const text = countText(row[item.pace], item)
          return (
            <button
              key={item.pace}
              type="button"
              className={`pace-bars__segment pace-bars__segment--${item.pace}`}
              style={{ flexGrow: row[item.pace] }}
              data-tip={text}
              aria-label={`${row.label}: ${text}. Ver en la lista`}
              onClick={() => onSelectSegment(row, item.pace)}
            />
          )
        })}
      </span>
      <span className="pace-bars__total">{total || '·'}</span>
    </li>
  )
}

export default function PaceBars({ rows, onSelectRow, onSelectSegment }) {
  if (rows.length === 0) return <p className="empty">No hay profes en este programa.</p>
  const maxTotal = Math.max(1, ...rows.map(totalOf))
  return (
    <div className="pace-bars">
      <ul className="pace-bars__legend" aria-hidden="true">
        {PACES.map(({ pace, label }) => (
          <li key={pace}><span className={`pace-bars__swatch pace-bars__segment--${pace}`} />{label}</li>
        ))}
      </ul>
      <ul className="pace-bars__rows">
        {rows.map((row) => (
          <Row key={row.key} row={row} maxTotal={maxTotal} onSelectRow={onSelectRow} onSelectSegment={onSelectSegment} />
        ))}
      </ul>
    </div>
  )
}
