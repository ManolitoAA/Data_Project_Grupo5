import { useEffect, useRef } from 'react'

// Native <dialog>: focus trap and Esc for free. `fields`: [{ name, label, isLong }], all of them required.
export default function FormDialog({ title, fields, submitLabel, onSubmit, onClose }) {
  const dialogRef = useRef(null)

  useEffect(() => { dialogRef.current.showModal() }, [])

  function handleSubmit(event) {
    event.preventDefault()
    const values = Object.fromEntries([...new FormData(event.target)].map(([name, value]) => [name, value.trim()]))
    const emptyField = fields.find(({ name }) => !values[name])
    if (emptyField) {
      // `required` accepts blank spaces.
      event.target.elements[emptyField.name].value = ''
      event.target.reportValidity()
      return
    }
    onSubmit(values)
    dialogRef.current.close()
  }

  return (
    <dialog ref={dialogRef} className="dialog" aria-labelledby="dialog-title" onClose={onClose}>
      <form className="dialog__form" onSubmit={handleSubmit}>
        <h2 id="dialog-title" className="dialog__title">{title}</h2>
        {fields.map(({ name, label, isLong }) => (
          <label key={name} className="field__label">
            {label}
            {isLong
              ? <textarea className="field__input" name={name} rows={3} maxLength={500} required />
              : <input className="field__input" name={name} maxLength={150} required />}
          </label>
        ))}
        <div className="actions">
          <button type="submit" className="button">{submitLabel}</button>
          <button type="button" className="button button--ghost" onClick={() => dialogRef.current.close()}>Cancelar</button>
        </div>
      </form>
    </dialog>
  )
}
