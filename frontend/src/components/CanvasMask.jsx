import { useRef, useEffect, useState, useCallback } from 'react'

export default function CanvasMask({ imageUrl, brushSize, onMaskReady }) {
  const imageCanvasRef = useRef(null)
  const maskCanvasRef = useRef(null)
  const [isDrawing, setIsDrawing] = useState(false)
  const [dimensions, setDimensions] = useState({ width: 512, height: 512 })

  // Draw the uploaded image onto the background canvas
  useEffect(() => {
    if (!imageUrl) return
    const img = new Image()
    img.onload = () => {
      const maxW = 512
      const scale = Math.min(1, maxW / img.naturalWidth)
      const w = Math.round(img.naturalWidth * scale)
      const h = Math.round(img.naturalHeight * scale)
      setDimensions({ width: w, height: h })

      const ctx = imageCanvasRef.current.getContext('2d')
      imageCanvasRef.current.width = w
      imageCanvasRef.current.height = h
      ctx.drawImage(img, 0, 0, w, h)

      maskCanvasRef.current.width = w
      maskCanvasRef.current.height = h
      // Black background (unmasked)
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

  const startDraw = (e) => {
    setIsDrawing(true)
    draw(e)
  }

  const draw = useCallback((e) => {
    if (!isDrawing && e.type !== 'mousedown') return
    const ctx = maskCanvasRef.current.getContext('2d')
    const { x, y } = getPos(e)
    ctx.fillStyle = 'white'
    ctx.beginPath()
    ctx.arc(x, y, brushSize / 2, 0, Math.PI * 2)
    ctx.fill()
  }, [isDrawing, brushSize, dimensions])

  const stopDraw = () => setIsDrawing(false)

  const clearMask = () => {
    const ctx = maskCanvasRef.current.getContext('2d')
    ctx.fillStyle = 'black'
    ctx.fillRect(0, 0, dimensions.width, dimensions.height)
  }

  const exportMask = useCallback(() => {
    return new Promise((resolve) => {
      maskCanvasRef.current.toBlob((blob) => resolve(blob), 'image/png')
    })
  }, [])

  // Expose exportMask via callback ref pattern
  useEffect(() => {
    if (onMaskReady) onMaskReady(exportMask)
  }, [exportMask, onMaskReady])

  return (
    <div style={{ position: 'relative', display: 'inline-block' }}>
      <canvas ref={imageCanvasRef} style={{ display: 'block' }} />
      <canvas
        ref={maskCanvasRef}
        style={{
          position: 'absolute', top: 0, left: 0,
          opacity: 0.5, cursor: 'crosshair',
        }}
        onMouseDown={startDraw}
        onMouseMove={draw}
        onMouseUp={stopDraw}
        onMouseLeave={stopDraw}
      />
      <button onClick={clearMask} style={{ marginTop: 8, display: 'block' }}>
        Clear Mask
      </button>
    </div>
  )
}
