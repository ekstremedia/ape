const clients = document.querySelectorAll('[data-client]')
for (const button of clients) {
  button.addEventListener('click', () => {
    for (const note of document.querySelectorAll('[data-note]')) {
      note.hidden = note.dataset.note !== button.dataset.client
    }
    for (const item of clients) item.setAttribute('aria-pressed', item === button)
    for (const name of document.querySelectorAll('code span')) {
      name.textContent = button.dataset.client === 'codex' ? '$' : '/'
    }
  })
}

for (const section of document.querySelectorAll('.snippet')) {
  const button = document.createElement('button')
  button.textContent = 'Copy'
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(section.querySelector('code').textContent)
      button.textContent = 'Copied'
    } catch {
      button.textContent = 'Select text'
    }
    setTimeout(() => { button.textContent = 'Copy' }, 1800)
  })
  section.append(button)
}
