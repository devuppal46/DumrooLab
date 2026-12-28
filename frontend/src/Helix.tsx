import { useEffect, useRef } from 'react'

// Draw a perspective projection of two twisted strands. Decorative only.
export function Helix() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const canvas = ref.current!
    const ctx = canvas.getContext('2d')!
    const render = () => {
      const w = canvas.clientWidth,
        h = canvas.clientHeight
      const d = Math.min(devicePixelRatio, 2)
      canvas.width = w * d
      canvas.height = h * d
      ctx.scale(d, d)
      let seed = 23
      const rand = () => {
        seed = (seed * 16807) % 2147483647
        return seed / 2147483647
      }
      function dot(x: number, y: number, r: number, alpha: number, color: string) {
        ctx.beginPath()
        ctx.fillStyle = 'rgba(' + color + ',' + alpha + ')'
        ctx.arc(x, y, r, 0, Math.PI * 2)
        ctx.fill()
      }
      for (let i = 0; i < 240; i++)
        dot(w * rand(), h * rand(), rand() * 1.2, rand() * 0.48, '117,243,218')
      ctx.translate(w * 0.56, h * 0.54)
      ctx.rotate(-0.68)
      const rad = Math.min(51, h * 0.23)
      for (let i = -66; i <= 66; i++) {
        const t = i * 0.068 + 0.42,
          x = i * 3.2
        const width = rad * (1 + 0.12 * Math.cos(t * 0.5))
        const wave = width * Math.sin(t),
          depth = Math.cos(t)
        if (i % 3 === 0) {
          const length = Math.abs(wave) * 2
          for (let j = 0; j < length; j += 3.7) {
            dot(x + depth * (j / length - 0.5) * 12, j - Math.abs(wave), 0.87, 0.52, '128,255,234')
          }
        }
        for (const s of [-1, 1]) {
          const z = (1 + s * depth) / 2
          for (let k = -3; k <= 3; k++) {
            const a = t + k * 0.021
            const y = width * Math.sin(a) * s + k * 1.55
            const offset = depth * s * 6 - k * 0.48
            const color = s === 1 ? '65,240,205' : '119,226,247'
            dot(x + offset, y, 0.67 + z * 0.55, (1 - Math.abs(k) * 0.16) * (0.5 + 0.5 * z), color)
          }
          if (i % 3 === 0) {
            dot(x + depth * s * 6, wave * s, 4 + z * 2, 0.12, '86,249,226')
            dot(x + depth * s * 6, wave * s, 1.2 + z * 1.25, 0.5 + 0.48 * z, '191,255,242')
          }
        }
      }
    }
    const observer = new ResizeObserver(render)
    observer.observe(canvas)
    render()
    return () => observer.disconnect()
  }, [])
  return <canvas ref={ref} aria-hidden="true" className="helix" />
}
