(() => {
  const root = document.documentElement
  const storageKey = 'pactvm-theme'
  let theme = 'light'
  try {
    if (localStorage.getItem(storageKey) === 'dark') theme = 'dark'
  } catch {
    // Theme switching still works when persistent storage is unavailable.
  }
  root.dataset.theme = theme

  document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById('theme-toggle')
    const label = document.getElementById('theme-label')
    const icon = document.getElementById('theme-icon')
    const images = [...document.querySelectorAll('[data-dark-src]')]
      .map(image => ({image, light: image.getAttribute('src'), dark: image.dataset.darkSrc}))

    function applyTheme() {
      root.dataset.theme = theme
      const dark = theme === 'dark'
      document.querySelector('meta[name="theme-color"]').content = dark ? '#0d1121' : '#f2f5fc'
      label.textContent = dark ? 'Light mode' : 'Dark mode'
      icon.textContent = dark ? '☀' : '☾'
      images.forEach(({image, light, dark: darkSource}) => {
        const source = dark ? darkSource : light
        if (image.getAttribute('src') !== source) image.src = source
      })
      window.dispatchEvent(new CustomEvent('pactvm-theme', {detail: theme}))
    }

    button.addEventListener('click', () => {
      theme = theme === 'dark' ? 'light' : 'dark'
      try {
        localStorage.setItem(storageKey, theme)
      } catch {
        // The setting remains applied to the current page.
      }
      applyTheme()
    })
    applyTheme()
  })
})()
