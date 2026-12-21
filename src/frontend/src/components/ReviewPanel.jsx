import { useEffect, useRef, useState } from 'react'

// Side panel to check a task's document before validating it. Native <dialog>: focus trap and Esc for free.
export default function ReviewPanel({ item, submittedLabel, onReview, onClose }) {
  const dialogRef = useRef(null)
  const [isRejecting, setIsRejecting] = useState(false)
  const [note, setNote] = useState('')

  useEffect(() => {
    dialogRef.current.showModal()
  }, [])

  return (
    <dialog ref={dialogRef} className="review" aria-labelledby="review-title" onClose={onClose}>
      <header className="review__header">
        <div>
          <h2 id="review-title" className="review__title"><strong>{item.teacherCode}</strong> · {item.taskName}</h2>
          <p className="validation__meta">{item.phaseName} · {submittedLabel}</p>
        </div>
        <button type="button" className="review__close" aria-label="Cerrar" onClick={() => dialogRef.current.close()}>×</button>
      </header>

      {item.document ? (
        <div className="review__document">
          <iframe className="review__preview" src={`${item.document.url}#navpanes=0&view=FitH`} title={`Documento: ${item.document.name}`} />
          <a className="review__open" href={item.document.url} target="_blank" rel="noreferrer">
            Abrir {item.document.name} en otra pestaña
          </a>
        </div>
      ) : (
        <p className="empty review__document">Esta tarea no tiene documento adjunto.</p>
      )}

      <footer className="review__footer">
        {isRejecting ? (
          <form
            className="validation__form"
            onSubmit={(event) => {
              event.preventDefault()
              onReview(item.progressId, 'rechazada', note.trim())
            }}
          >
            <label htmlFor="review-note" className="field__label">Motivo del rechazo (lo verá la profe)</label>
            <textarea id="review-note" className="field__input" rows={3} autoFocus value={note} onChange={(event) => setNote(event.target.value)} />
            <div className="validation__actions">
              <button type="submit" className="button" disabled={!note.trim()}>Enviar</button>
              <button type="button" className="button button--ghost" onClick={() => setIsRejecting(false)}>Cancelar</button>
            </div>
          </form>
        ) : (
          <div className="validation__actions">
            <button type="button" className="button" onClick={() => onReview(item.progressId, 'validada')}>Validar</button>
            <button type="button" className="button button--ghost" onClick={() => setIsRejecting(true)}>Rechazar</button>
          </div>
        )}
      </footer>
    </dialog>
  )
}
