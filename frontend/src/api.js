const BASE = '/api'

async function _handleError(res, fallback) {
  if (res.ok) return
  let msg = fallback
  try {
    const body = await res.json()
    if (body.detail) msg = body.detail
  } catch {}
  throw new Error(msg)
}

export async function createSession() {
  const res = await fetch(`${BASE}/sessions`, { method: 'POST' })
  await _handleError(res, 'Failed to create session')
  return res.json() // { session_id }
}

export async function listSessions() {
  const res = await fetch(`${BASE}/sessions`)
  await _handleError(res, 'Failed to list sessions')
  return res.json() // [{ session_id, created_at, original_image_url }]
}

export async function analyzeImage(sessionId, imageFile) {
  const form = new FormData()
  form.append('original_image', imageFile)
  const res = await fetch(`${BASE}/sessions/${sessionId}/analyze`, {
    method: 'POST',
    body: form,
  })
  await _handleError(res, 'Failed to analyze image')
  return res.json() // { session_id, context }
}

export async function refinePrompt(sessionId, userPrompt, context = '', maskedBlob = null, referenceFiles = []) {
  const form = new FormData()
  form.append('user_prompt', userPrompt)
  form.append('context', context)
  if (maskedBlob) form.append('masked_image', maskedBlob, 'masked_region.png')
  referenceFiles.forEach(f => form.append('reference_images', f))
  const res = await fetch(`${BASE}/sessions/${sessionId}/refine`, {
    method: 'POST',
    body: form,
  })
  await _handleError(res, 'Failed to refine prompt')
  return res.json() // { refined_prompt, suggestions }
}

export async function generateInpainting(sessionId, { maskBlob, userPrompt, refinedPrompt, context = '', referenceFiles = [], model = 'nano-banana-2' }) {
  const form = new FormData()
  form.append('mask_image', maskBlob, 'mask.png')
  form.append('user_prompt', userPrompt)
  form.append('refined_prompt', refinedPrompt || userPrompt)
  form.append('context', context)
  form.append('model', model)
  referenceFiles.forEach(f => form.append('reference_images', f))
  const res = await fetch(`${BASE}/sessions/${sessionId}/generate`, {
    method: 'POST',
    body: form,
  })
  await _handleError(res, 'Failed to generate inpainting')
  return res.json() // { iteration_id, result_image_url, quality_score, aesthetic_score, evaluation_feedback }
}

export async function refineTextPrompt(userPrompt, referenceFiles = []) {
  const form = new FormData()
  form.append('user_prompt', userPrompt)
  referenceFiles.forEach(f => form.append('reference_images', f))
  const res = await fetch(`${BASE}/refine-text-prompt`, { method: 'POST', body: form })
  await _handleError(res, 'Failed to refine prompt')
  return res.json() // { refined_prompt, suggestions }
}

export async function generateTextToImage(prompt, referenceFiles = [], model = 'nano-banana-2') {
  const form = new FormData()
  form.append('prompt', prompt)
  form.append('model', model)
  referenceFiles.forEach(f => form.append('reference_images', f))
  const res = await fetch(`${BASE}/text-to-image`, { method: 'POST', body: form })
  await _handleError(res, 'Failed to generate image')
  return res.json() // { result_image_url }
}

export async function evaluateIteration(sessionId, iterationId) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/iterations/${iterationId}/evaluate`, {
    method: 'POST',
  })
  await _handleError(res, 'Failed to evaluate iteration')
  return res.json() // { quality_score, aesthetic_score, feedback }
}

export async function getHistory(sessionId) {
  const res = await fetch(`${BASE}/sessions/${sessionId}/history`)
  await _handleError(res, 'Failed to get history')
  return res.json() // [{ iteration_id, ... }]
}
