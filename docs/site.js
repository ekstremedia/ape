const clients = document.querySelectorAll('[data-client]')
const methods = document.querySelectorAll('[data-method]')

function select(buttons, selected) {
  for (const button of buttons) button.setAttribute('aria-pressed', button === selected)
  const client = document.querySelector('[data-client][aria-pressed="true"]').dataset.client
  const method = document.querySelector('[data-method][aria-pressed="true"]').dataset.method
  for (const panel of document.querySelectorAll('[data-install]')) {
    panel.hidden = panel.dataset.install !== method
  }
  for (const note of document.querySelectorAll('[data-note]')) {
    note.hidden = note.dataset.note !== client
  }
  const prefix = client === 'codex' ? '$' : client === 'claude' && method === 'plugin' ? '/ape:' : '/'
  for (const name of document.querySelectorAll('code span')) name.textContent = prefix
}

for (const buttons of [clients, methods]) {
  for (const button of buttons) button.addEventListener('click', () => select(buttons, button))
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
