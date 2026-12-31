// Apply the saved theme before the first paint, so dark mode does not flash white.
// Same key and rules as next-themes in src/main.tsx (default: light).
try {
  var t = localStorage.getItem('theme')
  var dark = t === 'dark' || (t === 'system' && matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.add(dark ? 'dark' : 'light')
  document.documentElement.style.colorScheme = dark ? 'dark' : 'light'
} catch {}
