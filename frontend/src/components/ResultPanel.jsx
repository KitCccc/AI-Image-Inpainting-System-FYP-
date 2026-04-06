export default function ResultPanel({ current, history, onSelectIteration }) {
  if (!current && history.length === 0) {
    return (
      <div className="panel result-panel empty">
        <p>Results will appear here after generation.</p>
      </div>
    )
  }

  const display = current || history[history.length - 1]

  return (
    <div className="panel result-panel">
      <h3>Result</h3>

      {display?.result_image_url && (
        <>
          <img src={display.result_image_url} alt="Inpainting result" className="result-img" />
          <a href={display.result_image_url} download="inpainting_result.png" className="download-btn">
            ↓ Download
          </a>
        </>
      )}

      {display?.quality_score != null ? (
        <div className="scores">
          <div className="score-row">
            <span>Image Quality</span>
            <span>{display.quality_score.toFixed(1)} / 10</span>
          </div>
          <div className="score-row">
            <span>Aesthetic</span>
            <span>{display.aesthetic_score.toFixed(1)} / 10</span>
          </div>
          {display.evaluation_feedback && (
            <p className="feedback">{display.evaluation_feedback}</p>
          )}
        </div>
      ) : (
        display && <p className="feedback">Evaluation unavailable.</p>
      )}

      {history.length > 0 && (
        <div className="history-strip">
          <h4>Iterations</h4>
          <div className="thumbnails">
            {history.map((it, i) => (
              <div
                key={it.iteration_id}
                className={`thumb ${display?.iteration_id === it.iteration_id ? 'active' : ''}`}
                onClick={() => onSelectIteration(it)}
              >
                {it.result_image_url
                  ? <img src={it.result_image_url} alt={`v${i + 1}`} />
                  : <span>v{i + 1}</span>}
                <span>v{i + 1}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
