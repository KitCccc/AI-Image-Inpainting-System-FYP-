import { useState, useCallback } from 'react'
import { createSession, analyzeImage, refinePrompt, generateInpainting, getHistory } from './api'
import CanvasMask from './components/CanvasMask'
import PromptPanel from './components/PromptPanel'
import ResultPanel from './components/ResultPanel'
import SessionSidebar from './components/SessionSidebar'
import './App.css'

export default function App() {
  const [sessionId, setSessionId] = useState(null)
  const [imageUrl, setImageUrl] = useState(null)
  const [imageContext, setImageContext] = useState('')
  const [brushSize, setBrushSize] = useState(30)
  const [getMaskBlob, setGetMaskBlob] = useState(null)

  const [userPrompt, setUserPrompt] = useState('')
  const [refinedPrompt, setRefinedPrompt] = useState('')
  const [suggestions, setSuggestions] = useState([])
  const [referenceFile, setReferenceFile] = useState(null)

  const [current, setCurrent] = useState(null)
  const [history, setHistory] = useState([])

  const [isRefining, setIsRefining] = useState(false)
  const [isGenerating, setIsGenerating] = useState(false)
  const [error, setError] = useState(null)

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
      // Display image locally via object URL
      setImageUrl(URL.createObjectURL(file))
      // Send to backend for context analysis
      const result = await analyzeImage(sid, file)
      setImageContext(result.context || '')
    } catch (err) {
      setError(err.message)
    }
  }

  const handleRefine = async () => {
    if (!sessionId || !userPrompt) return
    setIsRefining(true)
    setError(null)
    try {
      const result = await refinePrompt(sessionId, userPrompt, imageContext)
      setRefinedPrompt(result.refined_prompt)
      setSuggestions(result.suggestions || [])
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
      const maskBlob = await getMaskBlob()
      const result = await generateInpainting(sessionId, {
        maskBlob,
        userPrompt,
        refinedPrompt: refinedPrompt || userPrompt,
        context: imageContext,
        referenceFile,
      })
      setCurrent(result)
      const hist = await getHistory(sessionId)
      setHistory(hist)
    } catch (err) {
      setError(err.message)
    } finally {
      setIsGenerating(false)
    }
  }

  const handleLoadSession = async (sid) => {
    setSessionId(sid)
    const hist = await getHistory(sid)
    setHistory(hist)
    if (hist.length > 0) {
      setCurrent(hist[hist.length - 1])
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>AI Image Inpainting System</h1>
        <SessionSidebar currentSessionId={sessionId} onSelectSession={handleLoadSession} />
      </header>

      {error && <div className="error-banner">{error}</div>}

      <div className="columns">
        {/* LEFT: Input */}
        <div className="panel input-panel">
          <h3>Image & Mask</h3>
          <input type="file" accept="image/*" onChange={handleImageUpload} />
          {imageUrl && (
            <>
              <CanvasMask
                imageUrl={imageUrl}
                brushSize={brushSize}
                onMaskReady={setGetMaskBlob}
              />
              <div className="brush-control">
                <label>Brush size: {brushSize}px</label>
                <input
                  type="range" min={5} max={80} value={brushSize}
                  onChange={(e) => setBrushSize(Number(e.target.value))}
                />
              </div>
            </>
          )}
        </div>

        {/* MIDDLE: Prompt */}
        <PromptPanel
          userPrompt={userPrompt}
          onUserPromptChange={setUserPrompt}
          refinedPrompt={refinedPrompt}
          suggestions={suggestions}
          onRefine={handleRefine}
          onGenerate={handleGenerate}
          isRefining={isRefining}
          isGenerating={isGenerating}
          referenceFile={referenceFile}
          onReferenceFileChange={setReferenceFile}
        />

        {/* RIGHT: Result */}
        <ResultPanel
          current={current}
          history={history}
          onSelectIteration={setCurrent}
        />
      </div>
    </div>
  )
}
