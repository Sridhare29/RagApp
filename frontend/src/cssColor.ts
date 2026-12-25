import { Color, SRGBColorSpace } from 'three'

let ctx: CanvasRenderingContext2D | null = null

// Reads a CSS custom property (declared in tokens.css) and converts it to a three.js Color,
// so the 3D scene uses the same tokens as the rest of the page.
export function cssColor(token: string): Color {
  const value = getComputedStyle(document.documentElement).getPropertyValue(token).trim()
  ctx ??= document.createElement('canvas').getContext('2d', { willReadFrequently: true })
  if (!ctx) return new Color(1, 1, 1)
  ctx.clearRect(0, 0, 1, 1)
  ctx.fillStyle = value
  ctx.fillRect(0, 0, 1, 1)
  const [r, g, b] = ctx.getImageData(0, 0, 1, 1).data
  return new Color().setRGB(r / 255, g / 255, b / 255, SRGBColorSpace)
}
