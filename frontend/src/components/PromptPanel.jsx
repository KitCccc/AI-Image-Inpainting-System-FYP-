export default function PromptPanel({
  userPrompt, onUserPromptChange,
  refinedPrompt, suggestions,
  onRefine, onGenerate,
  isRefining, isGenerating, elapsed,
  referenceFile, onReferenceFileChange,
}) {
  return (
    <div className="panel prompt-panel">
      <h3>Prompt</h3>

      <label>Your prompt</label>
      <textarea
        value={userPrompt}
        onChange={(e) => onUserPromptChange(e.target.value)}
        placeholder="Describe what you want to add or change..."
        rows={3}
      />

      <div className="button-row">
        <button onClick={onRefine} disabled={!userPrompt || isRefining}>
          {isRefining ? 'Refining...' : 'Refine Prompt'}
        </button>
      </div>

      {refinedPrompt && (
        <div className="refined-section">
          <label>Refined prompt</label>
          <div className="refined-prompt">{refinedPrompt}</div>
          {suggestions.length > 0 && (
            <ul className="suggestions">
              {suggestions.map((s, i) => <li key={i}>{s}</li>)}
            </ul>
          )}
        </div>
      )}

      <label style={{ marginTop: 16 }}>Reference image (optional)</label>
      <input
        type="file"
        accept="image/*"
        onChange={(e) => onReferenceFileChange(e.target.files[0] || null)}
      />

      <button
        className="generate-btn"
        onClick={onGenerate}
        disabled={!userPrompt || isGenerating}
      >
        {isGenerating ? `Generating... (${elapsed}s)` : 'Generate ▶'}
      </button>
    </div>
  )
}
