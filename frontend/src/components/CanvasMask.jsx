import { useRef, useEffect, useState, useCallback, useMemo } from 'react'

export default function CanvasMask({ imageUrl, brushSize, isErasing, onMaskReady }) {
  const imageCanvasRef = useRef(null)
  const maskCanvasRef = useRef(null)
  const containerRef = useRef(null)
  const [isDrawing, setIsDrawing] = useState(false)
  const [dimensions, setDimensions] = useState({ width: 512, height: 512 })
  const [containerSize, setContainerSize] = useState({ width: 0, height: 0 })

  // Track container size so the canvas can fill it
  useEffect(() => {
    if (!containerRef.current) return
    const obs = new ResizeObserver(entries => {
      const { width, height } = entries[0].contentRect
      setContainerSize({ width, height })
    })
    obs.observe(containerRef.current)
    return () => obs.disconnect()
  }, [])

  // Compute CSS display size — object-fit: contain behaviour
  const canvasDisplaySize = useMemo(() => {
    if (!containerSize.width || !containerSize.height || !dimensions.width) return null
    const cAR = containerSize.width / containerSize.height
    const iAR = dimensions.width / dimensions.height
    if (iAR >= cAR) {
      const w = containerSize.width
      return { width: w, height: Math.round(w / iAR) }
    } else {
      const h = containerSize.height
      return { width: Math.round(h * iAR), height: h }
    }
  }, [containerSize, dimensions])

  useEffect(() => {
    if (!imageUrl) return
    const img = new Image()
    img.onload = () => {
      // Cap pixel resolution so rendering stays fast; display size is handled via CSS
      const maxPixels = 1200
      const scale = Math.min(1, maxPixels / img.naturalWidth, maxPixels / img.naturalHeight)
      const w = Math.round(img.naturalWidth * scale)
      const h = Math.round(img.naturalHeight * scale)
      setDimensions({ width: w, height: h })

      const ctx = imageCanvasRef.current.getContext('2d')
      imageCanvasRef.current.width = w
      imageCanvasRef.current.height = h
      ctx.drawImage(img, 0, 0, w, h)

      maskCanvasRef.current.width = w
      maskCanvasRef.current.height = h
      const mCtx = maskCanvasRef.current.getContext('2d')
      mCtx.fillStyle = 'black'
      mCtx.fillRect(0, 0, w, h)
    }
    img.src = imageUrl
  }, [imageUrl])

  const getPos = (e) => {
    const rect = maskCanvasRef.current.getBoundingClientRect()
    return {
      x: (e.clientX - rect.left) * (dimensions.width / rect.width),
      y: (e.clientY - rect.top) * (dimensions.height / rect.height),
    }
  }

  const startDraw = (e) => { setIsDrawing(true); draw(e) }

  const draw = useCallback((e) => {
    if (!isDrawing && e.type !== 'mousedown') return
    const ctx = maskCanvasRef.current.getContext('2d')
    const { x, y } = getPos(e)
    ctx.fillStyle = isErasing ? 'black' : 'white'
    ctx.beginPath()
    ctx.arc(x, y, brushSize / 2, 0, Math.PI * 2)
    ctx.fill()
  }, [isDrawing, isErasing, brushSize, dimensions])

  const stopDraw = () => setIsDrawing(false)

  const clearMask = useCallback(() => {
    const ctx = maskCanvasRef.current.getContext('2d')
    ctx.fillStyle = 'black'
    ctx.fillRect(0, 0, dimensions.width, dimensions.height)
  }, [dimensions])

  const fillEntireMask = useCallback(() => {
    const ctx = maskCanvasRef.current.getContext('2d')
    ctx.fillStyle = 'white'
    ctx.fillRect(0, 0, dimensions.width, dimensions.height)
  }, [dimensions])

  const exportMask = useCallback(() => {
    return new Promise((resolve) => {
      maskCanvasRef.current.toBlob((blob) => resolve(blob), 'image/png')
    })
  }, [])

  const exportMaskedRegion = useCallback(() => {
    const maskCanvas = maskCanvasRef.current
    const imageCanvas = imageCanvasRef.current
    const { width, height } = dimensions
    const mCtx = maskCanvas.getContext('2d')
    const imageData = mCtx.getImageData(0, 0, width, height)
    const data = imageData.data

    let minX = width, minY = height, maxX = 0, maxY = 0
    let hasWhite = false
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if (data[(y * width + x) * 4] > 128) {
          hasWhite = true
          if (x < minX) minX = x
          if (x > maxX) maxX = x
          if (y < minY) minY = y
          if (y > maxY) maxY = y
        }
      }
    }
    if (!hasWhite) return Promise.resolve(null)

    const pad = 20
    const cx = Math.max(0, minX - pad)
    const cy = Math.max(0, minY - pad)
    const cw = Math.min(width - cx, maxX - minX + 1 + pad * 2)
    const ch = Math.min(height - cy, maxY - minY + 1 + pad * 2)
    const cropCanvas = document.createElement('canvas')
    cropCanvas.width = cw
    cropCanvas.height = ch
    cropCanvas.getContext('2d').drawImage(imageCanvas, cx, cy, cw, ch, 0, 0, cw, ch)
    return new Promise((resolve) => {
      cropCanvas.toBlob((blob) => resolve(blob), 'image/png')
    })
  }, [dimensions])

  useEffect(() => {
    if (onMaskReady) onMaskReady({ exportMask, exportMaskedRegion, clearMask, fillEntireMask })
  }, [exportMask, exportMaskedRegion, clearMask, fillEntireMask, onMaskReady])

  return (
    <div ref={containerRef} className="w-full h-full flex items-center justify-center">
      {canvasDisplaySize && (
        <div
          className="rounded-xl border border-slate-200 shadow-sm overflow-hidden"
          style={{ position: 'relative', width: canvasDisplaySize.width, height: canvasDisplaySize.height }}
        >
          <canvas
            ref={imageCanvasRef}
            style={{ display: 'block', width: '100%', height: '100%' }}
          />
          <canvas
            ref={maskCanvasRef}
            style={{
              position: 'absolute', top: 0, left: 0,
              width: '100%', height: '100%',
              opacity: 0.5, cursor: isErasing ? 'cell' : 'crosshair',
            }}
            onMouseDown={startDraw}
            onMouseMove={draw}
            onMouseUp={stopDraw}
            onMouseLeave={stopDraw}
          />
        </div>
      )}
    </div>
  )
}
