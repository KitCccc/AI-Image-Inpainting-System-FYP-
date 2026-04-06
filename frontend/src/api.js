const BASE = '/api'

export async function createSession() {
  const res = await fetch(`${BASE}/sessions`, { method: 'POST' })
  if (!res.ok) throw new Error('Failed to create session')
  return res.json() // { session_id }
}

export async function listSessions() {
  const res = await fetch(`${BASE}/sessions`)
  if (!res.ok) throw new Error('Failed to list sessions')
  return res.json() // [{ session_id, created_at, original_image_url }]
}

export async function analyzeImage(sessionId, imageFile) {
  const form = new FormData()
  form.append('original_image', imageFile)
  const res = await fetch(`${BASE}/sessions/${sessionId}/analyze`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error('Failed to analyze image')
  return res.json() // { session_id, context }
}

export async function refinePrompt(sessionId, userPrompt, context = '') {
  const res = await fetch(`${BASE}/sessions/${sessionId}/refine`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_prompt: userPrompt, context }),
  })
  if (!res.ok) throw new Error('Failed to refine prompt')
  return res.json() // { refined_prompt, suggestions }
}

export async function generateInpainting(sessionId, { maskBlob, userPrompt, refinedPrompt, context = '', referenceFile }) {
  const form = new FormData()
  form.append('mask_image', maskBlob, 'mask.png')
  form.append('user_prompt', userPrompt)
  form.append('refined_prompt', refinedPrompt || userPrompt)
  form.append('context', context)
  if (referenceFile) form.append('reference_image', referenceFile)
  const res = await fetch(`${BASE}/sessions/${sessionId}/generate`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error('Failed to generate inpainting')
  return res.json() // { iteration_id, result_image_url, quality_score, aesthetic_score, evaluation_feedback }
}

export async function evaluateIteration(sessionId, iterationId) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/iterations/${iterationId}/evaluate`, {
    method: 'POST',
  })
  if (!res.ok) throw new Error('Failed to evaluate iteration')
  return res.json() // { quality_score, aesthetic_score, feedback }
}

export async function getHistory(sessionId) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/history`)
  if (!res.ok) throw new Error('Failed to get history')
  return res.json() // [{ iteration_id, ... }]
}
