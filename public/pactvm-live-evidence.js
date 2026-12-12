const titles = {
  initial: 'First proposal',
  unauthorized: 'Unapproved signer',
  funded: 'Revised proposal',
}

function element(tag, className, text) {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text) node.textContent = text
  return node
}

function fingerprint(value) {
  const code = document.createElement('code')
  code.textContent = value.slice(0, 6) + '…' + value.slice(-5)
  code.title = value
  return code
}

function identity(label, value) {
  const line = document.createElement('span')
  line.append(label + ' ', fingerprint(value))
  return line
}

function balances({before, after}, unitLamports) {
  const amount = (state, status) => state.status === status ? state.escrow : 0
  const change = (label, status) => {
    const start = amount(before, status)
    const end = amount(after, status)
    return element('span', '', `${label} £${start}m → £${end}m`)
  }
  const refund = Math.max(0, after.wallets[1] - before.wallets[1]) / unitLamports
  const group = element('div', 'evidence-balances')
  group.append(change('Refundable', 'open'), change('Committed', 'funded'),
    element('span', '', `UK refund £${refund}m`))
  return group
}

export function renderRunEvidence(container, bundle, eventRole, inspect) {
  container.replaceChildren()
  if (!bundle) {
    container.append(element('p', 'evidence-empty', 'Run the negotiation to see the signed proposals.'))
    return
  }

  const harness = bundle.addresses.harness
  const key = element('p', 'evidence-key', 'Project harness key ')
  key.append(fingerprint(harness))
  const list = element('ol', 'evidence-list')
  for (const event of bundle.transactions) {
    const role = eventRole(event)
    if (!role || !['accepted', 'rejected'].includes(event.outcome)) continue

    const row = element('li', 'evidence-row')
    row.dataset.outcome = event.outcome
    const outcome = element('div', 'evidence-outcome')
    const decision = event.outcome === 'accepted' ? 'Accepted' : 'Rejected'
    const code = event.errorCode == null ? '' : ' · 0x' + event.errorCode.toString(16)
    outcome.append(element('strong', '', titles[role]), element('span', '', decision + code))

    // Earlier recordings used the project key for both proposals and omitted signer.
    const signer = event.signer || harness
    const details = element('div', 'evidence-identity')
    details.append(identity('Signer', signer), identity('Transaction', event.signature))
    const button = element('button', 'evidence-inspect', 'Inspect')
    button.type = 'button'
    button.setAttribute('aria-label', `Inspect ${titles[role].toLowerCase()} transaction`)
    button.addEventListener('click', () => inspect(event))
    row.append(outcome, details, balances(event, bundle.unitLamports), button)
    list.append(row)
  }
  container.append(key, list)
}
