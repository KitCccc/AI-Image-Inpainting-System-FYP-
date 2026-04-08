import { useState, useEffect } from 'react'
import { createSession, analyzeImage, refinePrompt, generateInpainting, evaluateIteration, getHistory } from './api'
import CanvasMask from './components/CanvasMask'
import PromptPanel from './components/PromptPanel'
import ResultPanel from './components/ResultPanel'
import TextToImagePanel from './components/TextToImagePanel'

export default function App() {
  const [mode, setMode] = useState('inpainting')

  const [sessionId, setSessionId] = useState(null)
  const [imageUrl, setImageUrl] = useState(null)
  const [imageContext, setImageContext] = useState('')
  const [brushSize, setBrushSize] = useState(30)
  const [isErasing, setIsErasing] = useState(false)
  const [getMaskBlob, setGetMaskBlob] = useState(null)
  const [getMaskedRegion, setGetMaskedRegion] = useState(null)
  const [getClearMask, setGetClearMask] = useState(null)

  const [userPrompt, setUserPrompt] = useState('')
  const [refinedPrompt, setRefinedPrompt] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [useRefined, setUseRefined] = useState(false)
  const [referenceFiles, setReferenceFiles] = useState([])
  const [imageSuggestions, setImageSuggestions] = useState([])
  const [selectedModel, setSelectedModel] = useState('nano-banana-2')
  const [getFillMask, setGetFillMask] = useState(null)

  const [current, setCurrent] = useState(null)
  const [history, setHistory] = useState([])

  const [refineStale, setRefineStale] = useState(false)
  const [isRefining, setIsRefining] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!isGenerating) { setElapsed(0); return }
    const start = Date.now()
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 1000)
    return () => clearInterval(id)
  }, [isGenerating])

  const handleImageUpload = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    setError(null)
    try {
      let sid = sessionId
      if (!sid) {
        const s = await createSession()
        sid = s.session_id
        setSessionId(sid)
      }
      setImageUrl(URL.createObjectURL(file))
      const result = await analyzeImage(sid, file)
      setImageContext(result.context || '')
      setImageSuggestions(result.suggestions || [])
    } catch (err) {
      setError(err.message)
    }
  }

  const handleUserPromptChange = (value) => {
    setUserPrompt(value)
    if (refinedPrompt && useRefined) setRefineStale(true)
  }

  const handleReferenceFilesChange = (files) => {
    setReferenceFiles(files)
    if (refinedPrompt) setRefineStale(true)
  }

  const handleRefine = async () => {
    if (!sessionId || !userPrompt) return
    setIsRefining(true)
    setError(null)
    try {
      let maskedBlob = null
      if (getMaskedRegion) maskedBlob = await getMaskedRegion()
      const result = await refinePrompt(sessionId, userPrompt, imageContext, maskedBlob, referenceFiles)
      setRefinedPrompt(result.refined_prompt)
      setSuggestions(result.suggestions || [])
      setUseRefined(true)
      setRefineStale(false)
    } catch (err) {
      setError('Refinement failed — your prompt will be used as-is.')
    } finally {
      setIsRefining(false)
    }
  }

  const handleGenerate = async () => {
    if (!sessionId || !userPrompt) return
    setIsGenerating(true)
    setError(null)
    try {
      // If no mask drawn, default to the full image
      const maskedRegion = getMaskedRegion ? await getMaskedRegion() : null
      if (!maskedRegion && getFillMask) getFillMask()

      const maskBlob = await getMaskBlob()
      const effectivePrompt = (useRefined && refinedPrompt) ? refinedPrompt : userPrompt
      const result = await generateInpainting(sessionId, {
        maskBlob,
        userPrompt,
        refinedPrompt: effectivePrompt,
        context: imageContext,
        referenceFiles,
        model: selectedModel,
      })
      setCurrent(result)

      try {
        const evalResult = await evaluateIteration(sessionId, result.iteration_id)
        setCurrent(prev =>
          prev?.iteration_id === result.iteration_id
            ? { ...prev, quality_score: evalResult.quality_score, aesthetic_score: evalResult.aesthetic_score, evaluation_feedback: evalResult.feedback }
            : prev
        )
      } catch {
        // evaluation failure is non-fatal
      }

      const hist = await getHistory(sessionId)
      setHistory(hist)
    } catch (err) {
      setError(err.message)
    } finally {
      setIsGenerating(false)
    }
  }

  const handleUseAsInpaintingInput = async (resultImageUrl) => {
    setError(null)
    try {
      let sid = sessionId
      if (!sid) {
        const s = await createSession()
        sid = s.session_id
        setSessionId(sid)
      }
      const res = await fetch(resultImageUrl)
      const blob = await res.blob()
      const file = new File([blob], 'from_t2i.png', { type: 'image/png' })
      setImageUrl(URL.createObjectURL(blob))
      const result = await analyzeImage(sid, file)
      setImageContext(result.context || '')
      setImageSuggestions(result.suggestions || [])
      setRefinedPrompt('')
      setSuggestions([])
      setUseRefined(false)
      setRefineStale(false)
      setCurrent(null)
      setMode('inpainting')
    } catch (err) {
      setError(err.message)
    }
  }

  const handleApplySuggestion = async (suggestion) => {
    if (!sessionId || !imageUrl) return
    if (getFillMask) getFillMask()
    setUserPrompt(suggestion)
    setRefinedPrompt('')
    setSuggestions([])
    setUseRefined(false)
    setRefineStale(false)
    setError(null)

    // Auto-refine
    setIsRefining(true)
    let refined = suggestion
    try {
      const maskedBlob = getMaskedRegion ? await getMaskedRegion() : null
      const refineResult = await refinePrompt(sessionId, suggestion, imageContext, maskedBlob, referenceFiles)
      refined = refineResult.refined_prompt || suggestion
      setRefinedPrompt(refined)
      setSuggestions(refineResult.suggestions || [])
      setUseRefined(true)
    } catch {
      // fall through using raw suggestion
    } finally {
      setIsRefining(false)
    }

    // Auto-generate
    setIsGenerating(true)
    try {
      const maskBlob = await getMaskBlob()
      const result = await generateInpainting(sessionId, {
        maskBlob,
        userPrompt: suggestion,
        refinedPrompt: refined,
        context: imageContext,
        referenceFiles,
        model: selectedModel,
      })
      setCurrent(result)
      try {
        const evalResult = await evaluateIteration(sessionId, result.iteration_id)
        setCurrent(prev =>
          prev?.iteration_id === result.iteration_id
            ? { ...prev, quality_score: evalResult.quality_score, aesthetic_score: evalResult.aesthetic_score, evaluation_feedback: evalResult.feedback }
            : prev
        )
      } catch {}
      const hist = await getHistory(sessionId)
      setHistory(hist)
    } catch (err) {
      setError(err.message)
    } finally {
      setIsGenerating(false)
    }
  }

  const handleIterate = async () => {
    if (!current?.result_image_url || !sessionId) return
    setError(null)
    try {
      const res = await fetch(current.result_image_url)
      const blob = await res.blob()
      const file = new File([blob], 'iteration.png', { type: 'image/png' })
      setImageUrl(URL.createObjectURL(blob))
      const result = await analyzeImage(sessionId, file)
      setImageContext(result.context || '')
      setImageSuggestions(result.suggestions || [])
      setRefinedPrompt('')
      setSuggestions([])
      setUseRefined(false)
      setRefineStale(false)
      setCurrent(null)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="flex flex-col h-screen">
      <header className="flex items-center justify-between px-6 py-3 bg-slate-900 text-white shadow-sm shrink-0">
        <h1 className="text-base font-semibold tracking-tight">AI Image Inpainting System</h1>
        <div className="flex gap-1">
          <button
            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors cursor-pointer ${
              mode === 'inpainting' ? 'bg-blue-600' : 'bg-white/10 hover:bg-white/20'
            }`}
            onClick={() => setMode('inpainting')}
          >
            Inpainting
          </button>
          <button
            className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors cursor-pointer ${
              mode === 't2i' ? 'bg-blue-600' : 'bg-white/10 hover:bg-white/20'
            }`}
            onClick={() => setMode('t2i')}
          >
            Text to Image
          </button>
        </div>
      </header>

      {error && (
        <div className="bg-red-50 border-b border-red-200 text-red-700 text-sm px-6 py-2 flex items-center gap-2 shrink-0">
          <span>⚠</span> {error}
        </div>
      )}

      {mode === 'inpainting' ? (
        <div className="grid grid-rows-[3fr_1fr] flex-1 overflow-hidden">
          {/* TOP ROW: Canvas (3/4 width) + Result (1/4 width) */}
          <div className="grid grid-cols-[3fr_1fr] overflow-hidden min-h-0">
            {/* Canvas area */}
            <div className="flex flex-col h-full border-r border-slate-200 bg-white min-w-0 overflow-hidden">
              {/* Top: heading + file upload */}
              <div className="flex flex-col gap-3 p-5 pb-3 shrink-0">
                <h3 className="text-sm font-semibold text-slate-700">Image &amp; Mask</h3>
                <input
                  type="file"
                  accept="image/*"
                  onChange={handleImageUpload}
                  className="block w-full text-sm text-slate-500
                    file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0
                    file:text-sm file:font-medium file:bg-slate-100 file:text-slate-700
                    hover:file:bg-slate-200 cursor-pointer"
                />
              </div>

              {/* Middle: canvas centered */}
              <div className="flex-1 p-4 overflow-hidden">
                {imageUrl && (
                  <CanvasMask
                    imageUrl={imageUrl}
                    brushSize={brushSize}
                    isErasing={isErasing}
                    onMaskReady={({ exportMask, exportMaskedRegion, clearMask, fillEntireMask }) => {
                      setGetMaskBlob(() => exportMask)
                      setGetMaskedRegion(() => exportMaskedRegion)
                      setGetClearMask(() => clearMask)
                      setGetFillMask(() => fillEntireMask)
                    }}
                  />
                )}
              </div>

              {/* Bottom: toolbar */}
              {imageUrl && (
                <div className="shrink-0 flex items-center gap-3 px-5 py-3 border-t border-slate-100">
                  <button
                    onClick={() => setIsErasing(e => !e)}
                    className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors cursor-pointer ${
                      isErasing
                        ? 'bg-amber-100 text-amber-700 ring-1 ring-amber-300'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    {isErasing ? '◉ Eraser (on)' : '◉ Eraser'}
                  </button>
                  <button
                    onClick={() => getClearMask && getClearMask()}
                    className="px-3 py-1.5 rounded-lg text-sm font-medium bg-slate-100 text-slate-700 hover:bg-slate-200 transition-colors cursor-pointer"
                  >
                    Clear Mask
                  </button>
                  <div className="w-px h-5 bg-slate-200 mx-1" />
                  <label className="text-xs text-slate-500 shrink-0">Brush: {brushSize}px</label>
                  <input
                    type="range" min={5} max={200} value={brushSize}
                    onChange={(e) => setBrushSize(Number(e.target.value))}
                    className="flex-1 accent-blue-600"
                  />
                </div>
              )}
            </div>

            {/* Result area */}
            <ResultPanel
              current={current}
              history={history}
              onSelectIteration={setCurrent}
              onIterate={handleIterate}
            />
          </div>

          {/* BOTTOM ROW: Prompt (full width) */}
          <PromptPanel
            userPrompt={userPrompt}
            onUserPromptChange={handleUserPromptChange}
            refinedPrompt={refinedPrompt}
            suggestions={suggestions}
            useRefined={useRefined}
            onUseRefinedChange={setUseRefined}
            onRefine={handleRefine}
            onGenerate={handleGenerate}
            isRefining={isRefining}
            isGenerating={isGenerating}
            elapsed={elapsed}
            referenceFiles={referenceFiles}
            onReferenceFilesChange={handleReferenceFilesChange}
            refineStale={refineStale}
            selectedModel={selectedModel}
            onModelChange={setSelectedModel}
            imageSuggestions={imageSuggestions}
            onApplySuggestion={handleApplySuggestion}
          />
        </div>
      ) : (
        <TextToImagePanel onUseAsInput={handleUseAsInpaintingInput} />
      )}
    </div>
  )
}
