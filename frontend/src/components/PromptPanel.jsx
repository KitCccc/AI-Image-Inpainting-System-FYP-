import { useRef } from 'react'

export default function PromptPanel({
  userPrompt, onUserPromptChange,
  refinedPrompt, suggestions,
  useRefined, onUseRefinedChange,
  onRefine, onGenerate,
  isRefining, isGenerating, elapsed,
  referenceFiles, onReferenceFilesChange,
  refineStale,
  selectedModel, onModelChange,
  imageSuggestions, onApplySuggestion,
}) {
  const refFileInputRef = useRef(null)

  const clearReferenceFiles = () => {
    if (refFileInputRef.current) refFileInputRef.current.value = ''
    onReferenceFilesChange([])
  }

  return (
    <div className="flex flex-row h-full p-4 gap-4 bg-white border-t border-slate-200 overflow-hidden">

      {/* 1. User Prompt */}
      <div className="flex flex-col flex-1 min-w-0 gap-1.5">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Prompt</label>
        <textarea
          value={userPrompt}
          onChange={(e) => onUserPromptChange(e.target.value)}
          placeholder="Describe what you want to add or change..."
          className="flex-1 border border-slate-200 rounded-xl p-3 text-sm resize-none
            focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent
            text-slate-800 placeholder-slate-400 bg-white"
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

      {/* 2. AI Suggestions */}
      <div className="w-56 shrink-0 flex flex-col gap-1.5 overflow-hidden">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider shrink-0">
          AI Suggestions
        </label>
        {imageSuggestions?.length > 0 ? (
          <div className="flex flex-col gap-1.5 overflow-y-auto">
            {imageSuggestions.map((s, i) => (
              <div key={i} className="flex items-start gap-2 bg-amber-50 border border-amber-100 rounded-lg px-2.5 py-2">
                <p className="text-xs text-slate-700 leading-relaxed flex-1">{s}</p>
                <button
                  onClick={() => onApplySuggestion(s)}
                  disabled={isRefining || isGenerating}
                  className="shrink-0 px-2 py-0.5 text-xs font-medium bg-amber-500 hover:bg-amber-600 text-white rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                >
                  Apply
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="flex-1 flex items-center justify-center border border-dashed border-slate-200 rounded-xl">
            <p className="text-xs text-slate-400 text-center px-3">Upload an image to get suggestions</p>
          </div>
        )}
      </div>

      {/* 3. Refined Prompt */}
      <div className="w-56 shrink-0 flex flex-col gap-1.5 overflow-hidden">
        <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider shrink-0">
          Refined Prompt
        </label>
        {refinedPrompt ? (
          <div className="flex-1 flex flex-col gap-2 bg-blue-50 border border-blue-100 rounded-xl p-3 overflow-y-auto">
            <p className="text-xs text-slate-700 leading-relaxed">{refinedPrompt}</p>
            {suggestions.length > 0 && (
              <ul className="space-y-0.5 text-xs text-slate-500 list-disc list-inside">
                {suggestions.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            )}
          </div>
        ) : (
          <div className="flex-1 flex items-center justify-center border border-dashed border-slate-200 rounded-xl">
            <p className="text-xs text-slate-400 text-center px-3">Click "Refine Prompt" to generate</p>
          </div>
        )}
      </div>

      {/* 4. Control Panel */}
      <div className="w-52 shrink-0 flex flex-col justify-between gap-2">
        {/* Model selector */}
        <div className="flex flex-col gap-1">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Model</label>
          <select
            value={selectedModel}
            onChange={(e) => onModelChange(e.target.value)}
            className="text-xs border border-slate-200 rounded-lg px-2 py-1.5 bg-white text-slate-700 focus:outline-none focus:ring-1 focus:ring-blue-500 cursor-pointer"
          >
            <option value="nano-banana-2">Nano-Banana 2 (HD)</option>
            <option value="nano-banana-pro">Nano-Banana Pro</option>
            <option value="nano-banana">nano-banana (Fast)</option>
            <option value="grok-imagine-image">Grok Imagine (Creative)</option>
          </select>
        </div>

        {/* Reference images */}
        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
            Reference Images
          </label>
          <input
            ref={refFileInputRef}
            type="file"
            accept="image/*"
            multiple
            onChange={(e) => onReferenceFilesChange(Array.from(e.target.files).slice(0, 3))}
            className="block w-full text-xs text-slate-500
              file:mr-2 file:py-1 file:px-2 file:rounded-lg file:border-0
              file:text-xs file:font-medium file:bg-slate-100 file:text-slate-700
              hover:file:bg-slate-200 cursor-pointer"
          />
          {referenceFiles.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-500">{referenceFiles.length} file(s) selected</span>
              <button
                onClick={clearReferenceFiles}
                className="text-xs text-red-500 hover:text-red-700 cursor-pointer"
              >
                Clear
              </button>
            </div>
          )}
        </div>

        <div className="flex flex-col gap-2">
          {/* Use prompt */}
          <div className="flex flex-col gap-1">
            <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Use Prompt
            </label>
            <div className="flex gap-3">
              <label className="flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer">
                <input type="radio" className="accent-blue-600" checked={useRefined} onChange={() => onUseRefinedChange(true)} disabled={!refinedPrompt} />
                Refined
              </label>
              <label className="flex items-center gap-1.5 text-xs text-slate-600 cursor-pointer">
                <input type="radio" className="accent-blue-600" checked={!useRefined} onChange={() => onUseRefinedChange(false)} />
                Original
              </label>
            </div>
          </div>

          <button
            onClick={onRefine}
            disabled={!userPrompt || isRefining}
            className="w-full px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-sm font-medium text-slate-700 transition-colors disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            {isRefining ? 'Refining...' : 'Refine Prompt'}
          </button>
          {refineStale && (
            <p className="text-xs text-amber-600 leading-tight">
              Reference images changed — refine again before generating.
            </p>
          )}
          <button
            onClick={onGenerate}
            disabled={!userPrompt || isGenerating || isRefining || refineStale}
            className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700
              text-white font-semibold text-sm shadow-sm transition-colors
              disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            {isGenerating ? `⏳ ${elapsed}s` : 'Generate ▶'}
          </button>
        </div>
      </div>
    </div>
  )
}
