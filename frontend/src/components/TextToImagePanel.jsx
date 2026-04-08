import { useState, useEffect, useRef } from 'react'
import { refineTextPrompt, generateTextToImage } from '../api'

function ImageLightbox({ src, onClose }) {
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [isDragging, setIsDragging] = useState(false)
  const containerRef = useRef(null)
  const dragRef = useRef({ active: false, lastX: 0, lastY: 0 })

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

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
      <div
        className="absolute top-4 left-1/2 -translate-x-1/2 flex items-center gap-1 bg-black/60 backdrop-blur-sm rounded-xl px-3 py-1.5 z-10 select-none"
        onClick={e => e.stopPropagation()}
      >
        <button onClick={() => setZoom(z => Math.min(8, z * 1.25))} className="text-white w-7 h-7 flex items-center justify-center rounded-lg hover:bg-white/20 text-xl font-light cursor-pointer">+</button>
        <span className="text-white text-xs font-mono w-12 text-center">{Math.round(zoom * 100)}%</span>
        <button onClick={() => setZoom(z => Math.max(0.25, z / 1.25))} className="text-white w-7 h-7 flex items-center justify-center rounded-lg hover:bg-white/20 text-xl font-light cursor-pointer">−</button>
        <div className="w-px h-4 bg-white/30 mx-1" />
        <button onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }) }} className="text-white text-xs px-2 h-7 rounded-lg hover:bg-white/20 cursor-pointer">Reset</button>
        <div className="w-px h-4 bg-white/30 mx-1" />
        <button onClick={onClose} className="text-white w-7 h-7 flex items-center justify-center rounded-lg hover:bg-red-500/60 text-xl cursor-pointer">×</button>
      </div>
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

export default function TextToImagePanel({ onUseAsInput }) {
  const [prompt, setPrompt] = useState('')
  const [referenceFiles, setReferenceFiles] = useState([])
  const refFileInputRef = useRef(null)

  const [refinedPrompt, setRefinedPrompt] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [useRefined, setUseRefined] = useState(false)
  const [isRefining, setIsRefining] = useState(false)
  const [refineStale, setRefineStale] = useState(false)

  const [selectedModel, setSelectedModel] = useState('nano-banana-2')
  const [isGenerating, setIsGenerating] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [lightboxOpen, setLightboxOpen] = useState(false)

  const handleReferenceFilesChange = (files) => {
    setReferenceFiles(files)
    if (refinedPrompt) setRefineStale(true)
  }

  const handleRefine = async () => {
    if (!prompt) return
    setIsRefining(true)
    setError(null)
    try {
      const data = await refineTextPrompt(prompt, referenceFiles)
      setRefinedPrompt(data.refined_prompt)
      setSuggestions(data.suggestions || [])
      setUseRefined(true)
      setRefineStale(false)
    } catch (err) {
      setError('Refinement failed — your prompt will be used as-is.')
    } finally {
      setIsRefining(false)
    }
  }

  const handleGenerate = async () => {
    if (!prompt) return
    setIsGenerating(true)
    setError(null)
    const start = Date.now()
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 1000)
    try {
      const effectivePrompt = (useRefined && refinedPrompt) ? refinedPrompt : prompt
      const data = await generateTextToImage(effectivePrompt, referenceFiles, selectedModel)
      setResult(data.result_image_url)
    } catch (err) {
      setError(err.message)
    } finally {
      clearInterval(timer)
      setElapsed(0)
      setIsGenerating(false)
    }
  }

  return (
    <div className="flex flex-1 overflow-hidden bg-slate-50">
      {/* LEFT: Prompt */}
      <div className="w-[460px] shrink-0 flex flex-col p-5 gap-5 overflow-y-auto border-r border-slate-200 bg-white">
        <h3 className="text-sm font-semibold text-slate-700">Text to Image</h3>

        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Your Prompt</label>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Describe the image you want to generate..."
            rows={4}
            className="w-full border border-slate-200 rounded-xl p-3 text-sm
              focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent
              resize-none text-slate-800 placeholder-slate-400 bg-white"
          />
          <p className="text-xs text-slate-400 leading-relaxed">
            Tip: Wrap the main object and key details in{' '}
            <code className="bg-slate-100 px-1 rounded text-slate-600">[brackets]</code>{' '}
            to lock them into the refined prompt — e.g.{' '}
            <strong className="text-slate-500">[Dog]</strong>,{' '}
            <strong className="text-slate-500">[Red Car]</strong>,{' '}
            <strong className="text-slate-500">[Sunset Sky]</strong>
          </p>
        </div>

        <button
          onClick={handleRefine}
          disabled={!prompt || isRefining}
          className="self-start px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-sm font-medium text-slate-700 transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
        >
          {isRefining ? 'Refining...' : 'Refine Prompt'}
        </button>

        {refinedPrompt && (
          <div className="bg-blue-50 border border-blue-100 rounded-xl p-4 space-y-3">
            <p className="text-xs font-semibold text-blue-600 uppercase tracking-wider">Refined Prompt</p>
            <p className="text-sm text-slate-700 leading-relaxed">{refinedPrompt}</p>
            {suggestions.length > 0 && (
              <ul className="space-y-1 text-xs text-slate-500 list-disc list-inside">
                {suggestions.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            )}
            <div className="flex gap-4 pt-1">
              <label className="flex items-center gap-2 text-sm text-slate-600 cursor-pointer">
                <input type="radio" className="accent-blue-600" checked={useRefined} onChange={() => setUseRefined(true)} />
                Use refined
              </label>
              <label className="flex items-center gap-2 text-sm text-slate-600 cursor-pointer">
                <input type="radio" className="accent-blue-600" checked={!useRefined} onChange={() => setUseRefined(false)} />
                Use original
              </label>
            </div>
          </div>
        )}

        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Reference Images{' '}
            <span className="text-slate-400 normal-case font-normal">(optional, up to 3)</span>
          </label>
          <input
            ref={refFileInputRef}
            type="file"
            accept="image/*"
            multiple
            onChange={(e) => handleReferenceFilesChange(Array.from(e.target.files).slice(0, 3))}
            className="block w-full text-sm text-slate-500
              file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0
              file:text-sm file:font-medium file:bg-slate-100 file:text-slate-700
              hover:file:bg-slate-200 cursor-pointer"
          />
          {referenceFiles.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-500">{referenceFiles.length} file(s) selected</span>
              <button
                onClick={() => { if (refFileInputRef.current) refFileInputRef.current.value = ''; handleReferenceFilesChange([]) }}
                className="text-xs text-red-500 hover:text-red-700 cursor-pointer"
              >
                Clear
              </button>
            </div>
          )}
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Model</label>
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="text-xs border border-slate-200 rounded-lg px-2 py-1.5 bg-white text-slate-700 focus:outline-none focus:ring-1 focus:ring-blue-500 cursor-pointer"
          >
            <option value="nano-banana-2">Nano-Banana 2 (HD)</option>
            <option value="nano-banana-pro">Nano-Banana Pro</option>
            <option value="nano-banana">nano-banana (Fast)</option>
            <option value="grok-imagine-image">Grok Imagine (Creative)</option>
          </select>
        </div>

        {error && <p className="text-sm text-red-600">{error}</p>}

        {refineStale && (
          <p className="text-xs text-amber-600 leading-tight">
            Reference images changed — refine again before generating.
          </p>
        )}

        <button
          onClick={handleGenerate}
          disabled={!prompt || isGenerating || refineStale}
          className="mt-auto w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700
            text-white font-semibold text-sm shadow-sm transition-colors
            disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
        >
          {isGenerating ? `⏳ Generating... (${elapsed}s)` : 'Generate ▶'}
        </button>
      </div>

      {/* RIGHT: Result */}
      <div className="flex-1 flex flex-col p-5 gap-5 overflow-y-auto bg-white items-center justify-center">
        {result ? (
          <div className="flex flex-col gap-4 w-full items-center">
            <h3 className="text-sm font-semibold text-slate-700 self-start">Result</h3>
            <img
              src={result}
              alt="Generated"
              className="max-h-[60vh] max-w-full object-contain rounded-xl border border-slate-200 cursor-zoom-in"
              onClick={() => setLightboxOpen(true)}
              title="Click to view full size"
            />
            <div className="flex gap-2 w-full max-w-sm">
              <a
                href={result}
                download="generated.png"
                className="flex-1 text-center py-2 rounded-lg bg-slate-600 hover:bg-slate-700 text-white text-sm font-medium transition-colors"
              >
                ↓ Download
              </a>
              <button
                className="flex-1 py-2 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-sm font-medium transition-colors cursor-pointer"
                onClick={() => onUseAsInput(result)}
              >
                → Use as Inpainting Input
              </button>
            </div>
          </div>
        ) : (
          <p className="text-slate-400 text-sm">Result will appear here after generation.</p>
        )}
      </div>

      {lightboxOpen && result && (
        <ImageLightbox src={result} onClose={() => setLightboxOpen(false)} />
      )}
    </div>
  )
}
