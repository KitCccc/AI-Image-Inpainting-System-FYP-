import { useState, useEffect, useRef } from 'react'

function ImageLightbox({ src, onClose }) {
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [isDragging, setIsDragging] = useState(false)
  const containerRef = useRef(null)
  const dragRef = useRef({ active: false, lastX: 0, lastY: 0 })

  // Escape key
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  // Wheel zoom — needs passive:false to call preventDefault
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const onWheel = (e) => {
      e.preventDefault()
      const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12
      setZoom(z => Math.max(0.25, Math.min(8, z * factor)))
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [])

  const onMouseDown = (e) => {
    if (e.button !== 0) return
    dragRef.current = { active: true, lastX: e.clientX, lastY: e.clientY }
    setIsDragging(true)
    e.preventDefault()
  }

  const onMouseMove = (e) => {
    if (!dragRef.current.active) return
    const dx = e.clientX - dragRef.current.lastX
    const dy = e.clientY - dragRef.current.lastY
    dragRef.current.lastX = e.clientX
    dragRef.current.lastY = e.clientY
    setPan(p => ({ x: p.x + dx, y: p.y + dy }))
  }

  const stopDrag = () => {
    dragRef.current.active = false
    setIsDragging(false)
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/85 flex items-center justify-center" onClick={onClose}>
      {/* Controls */}
      <div
        className="absolute top-4 left-1/2 -translate-x-1/2 flex items-center gap-1 bg-black/60 backdrop-blur-sm rounded-xl px-3 py-1.5 z-10 select-none"
        onClick={e => e.stopPropagation()}
      >
        <button
          onClick={() => setZoom(z => Math.min(8, z * 1.25))}
          className="text-white w-7 h-7 flex items-center justify-center rounded-lg hover:bg-white/20 text-xl font-light cursor-pointer"
        >+</button>
        <span className="text-white text-xs font-mono w-12 text-center">{Math.round(zoom * 100)}%</span>
        <button
          onClick={() => setZoom(z => Math.max(0.25, z / 1.25))}
          className="text-white w-7 h-7 flex items-center justify-center rounded-lg hover:bg-white/20 text-xl font-light cursor-pointer"
        >−</button>
        <div className="w-px h-4 bg-white/30 mx-1" />
        <button
          onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }) }}
          className="text-white text-xs px-2 h-7 rounded-lg hover:bg-white/20 cursor-pointer"
        >Reset</button>
        <div className="w-px h-4 bg-white/30 mx-1" />
        <button
          onClick={onClose}
          className="text-white w-7 h-7 flex items-center justify-center rounded-lg hover:bg-red-500/60 text-xl cursor-pointer"
        >×</button>
      </div>

      {/* Image area */}
      <div
        ref={containerRef}
        className="w-full h-full flex items-center justify-center overflow-hidden"
        style={{ cursor: isDragging ? 'grabbing' : 'grab' }}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={stopDrag}
        onMouseLeave={stopDrag}
        onClick={e => e.stopPropagation()}
      >
        <img
          src={src}
          alt="Full view"
          draggable={false}
          style={{
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
            transformOrigin: 'center',
            maxWidth: '90vw',
            maxHeight: '90vh',
            objectFit: 'contain',
            userSelect: 'none',
            pointerEvents: 'none',
            willChange: 'transform',
          }}
        />
      </div>

      <p className="absolute bottom-4 left-1/2 -translate-x-1/2 text-white/40 text-xs select-none pointer-events-none">
        Scroll to zoom · Drag to pan · Click outside or Esc to close
      </p>
    </div>
  )
}

export default function ResultPanel({ current, history, onSelectIteration, onIterate }) {
  const [lightboxSrc, setLightboxSrc] = useState(null)

  if (!current && history.length === 0) {
    return (
      <div className="h-full flex items-center justify-center bg-white border-l border-slate-200">
        <p className="text-slate-400 text-sm text-center px-4">Results will appear here after generation.</p>
      </div>
    )
  }

  const display = current || history[history.length - 1]

  return (
    <div className="h-full flex flex-col bg-white border-l border-slate-200 overflow-hidden">
      <div className="flex flex-col h-full p-4 gap-3 overflow-hidden">

        <h3 className="text-sm font-semibold text-slate-700 shrink-0">Result</h3>

        {/* Image fills remaining vertical space */}
        {display?.result_image_url && (
          <div className="flex-1 min-h-0 flex items-center justify-center">
            <img
              src={display.result_image_url}
              alt="Inpainting result"
              className="max-w-full max-h-full object-contain rounded-xl border border-slate-200 cursor-zoom-in"
              onClick={() => setLightboxSrc(display.result_image_url)}
              title="Click to view full size"
            />
          </div>
        )}

        {/* Action buttons */}
        {display?.result_image_url && (
          <div className="flex gap-2 shrink-0">
            <a
              href={display.result_image_url}
              download="inpainting_result.png"
              className="flex-1 text-center py-2 rounded-lg bg-slate-600 hover:bg-slate-700 text-white text-sm font-medium transition-colors"
            >
              ↓ Download
            </a>
            <button
              onClick={onIterate}
              disabled={display?.iteration_id !== current?.iteration_id}
              title="Use this result as the new input image"
              className="flex-1 py-2 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            >
              ↺ Do Iterations
            </button>
          </div>
        )}

        {/* Scores */}
        {display?.quality_score != null ? (
          <div className="shrink-0 space-y-2 bg-slate-50 rounded-xl p-3">
            {[['Image Quality', display.quality_score], ['Aesthetic', display.aesthetic_score]].map(([label, score]) => (
              <div key={label}>
                <div className="flex justify-between text-xs text-slate-500 mb-1">
                  <span>{label}</span>
                  <span className="font-semibold text-slate-700">{score?.toFixed(1)}/10</span>
                </div>
                <div className="w-full bg-slate-200 rounded-full h-1.5">
                  <div
                    className="bg-blue-500 rounded-full h-1.5 transition-all"
                    style={{ width: `${(score || 0) * 10}%` }}
                  />
                </div>
              </div>
            ))}
            {display.evaluation_feedback && (
              <p className="text-xs text-slate-500 leading-relaxed pt-1">{display.evaluation_feedback}</p>
            )}
          </div>
        ) : (
          display && <p className="text-xs text-slate-400 shrink-0">Evaluation unavailable.</p>
        )}

        {/* History thumbnails */}
        {history.length > 0 && (
          <div className="shrink-0 space-y-1.5">
            <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">History</h4>
            <div className="flex gap-2 overflow-x-auto pb-1">
              {history.map((it, i) => (
                <button
                  key={it.iteration_id}
                  onClick={() => onSelectIteration(it)}
                  className={`shrink-0 w-14 rounded-lg overflow-hidden border-2 transition-all text-center cursor-pointer ${
                    display?.iteration_id === it.iteration_id
                      ? 'border-blue-500 shadow-md'
                      : 'border-slate-200 hover:border-slate-400'
                  }`}
                >
                  {it.result_image_url && (
                    <img src={it.result_image_url} alt={`v${i + 1}`} className="w-14 h-14 object-cover" />
                  )}
                  <span className="block text-xs py-0.5 text-slate-500">v{i + 1}</span>
                </button>
              ))}
            </div>
          </div>
        )}

      </div>

      {lightboxSrc && (
        <ImageLightbox src={lightboxSrc} onClose={() => setLightboxSrc(null)} />
      )}
    </div>
  )
}
