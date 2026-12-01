export function tip(e, html) {
  const el = document.getElementById('tip')
  if (!el) return
  if (!html) { el.style.opacity = 0; return }
  el.innerHTML = html
  el.style.opacity = 1
  el.style.left = Math.min(e.clientX + 12, innerWidth - 310) + 'px'
  el.style.top = e.clientY + 12 + 'px'
}
