import {renderRunEvidence} from './pactvm-live-evidence.js'

const get = id => document.getElementById(id)
const money = value => `£${value}m`
const noFunds = 'Contributions lock together once every signed condition is met.'
const partners = ['Japan', 'United Kingdom', 'Singapore']
const caps = [80, 75, 50]
const views = ['project', 'rules', 'negotiation', 'verification']
const nextLabels = ['Inspect the rules', 'Run the negotiation', 'Verify the run']
const stages = {
  initial: {prefix: 'first', endpoint: 'start', label: 'Submit first deal', playback: 'Play first deal',
    note: 'Singapore’s share tests Japan’s £50m minimum.'},
  unauthorized: {prefix: 'signer', endpoint: 'unauthorized', label: 'Test unapproved signer',
    playback: 'Play signer rejection', note: 'Test the revised split with an unapproved demo key.',
    fields: ['unauth-jp', 'unauth-uk', 'unauth-sg']},
  funded: {prefix: 'second', endpoint: 'revise', label: 'Fund with project signer',
    playback: 'Play funding decision', note: 'The agent revises the split after the first decision.',
    fields: ['rev-jp', 'rev-uk', 'rev-sg']},
}
const roleNames = Object.keys(stages)
const flowButtons = [...document.querySelectorAll('[data-flow]')]
let phase = 'ready'
let scene = () => {}
let network = () => {}
let settlementNetwork = () => {}
let id, evidence, archive
let selectedFlow = 'mandates'
let currentView = 0
let automatic = false

import('./datacentre-scene.js').then(module => {
  scene = module.mountDataCentre(get('campus'))
  scene(phase)
}).catch(() => {})

import('./pactvm-network.js').then(module => {
  network = module.mountPactNetwork(get('network'))
  settlementNetwork = module.mountPactNetwork(get('settlement-network'))
  updateNetwork()
}).catch(() => {})

function showView(focus = false) {
  const view = location.hash.slice(1)
  currentView = view === 'proof' ? 3 : Math.max(0, views.indexOf(view))
  views.forEach((name, index) => {
    const active = index === currentView
    get(name).hidden = !active
    const link = document.querySelector(`.view-nav a[href="#${name}"]`)
    if (active) link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  })
  const previous = get('previous-view')
  const next = get('next-view')
  previous.hidden = currentView === 0
  next.hidden = currentView === views.length - 1
  if (!previous.hidden) previous.href = '#' + views[currentView - 1]
  if (!next.hidden) {
    next.href = '#' + views[currentView + 1]
    next.textContent = nextLabels[currentView] + ' →'
  }
  get('view-position').textContent = `0${currentView + 1} / 0${views.length}`
  if (focus) {
    get(views[currentView] + '-title').focus({preventScroll: true})
    window.scrollTo({top: 0, behavior: 'instant'})
  }
}

window.addEventListener('hashchange', () => showView(true))
window.addEventListener('keydown', event => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
      event.target.closest('input, select, textarea, [contenteditable]') || document.querySelector('dialog[open]')) return
  const move = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
  if (!move || !views[currentView + move]) return
  event.preventDefault()
  location.hash = views[currentView + move]
})
get('open-trace').addEventListener('click', () => get('trace').showModal())

async function request(endpoint, {method = 'POST', data} = {}) {
  const response = await fetch(`/api/datacentre/${endpoint}`, {
    method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data),
    cache: 'no-store', signal: AbortSignal.timeout(115_000),
  })
  if (!(response.headers.get('content-type') || '').includes('application/json')) {
    throw new Error('Start the local demo server to submit Solana transactions.')
  }
  const result = await response.json()
  if (!response.ok) throw new Error(result.error)
  return result
}

// Old local recordings store the same outcomes without explicit event roles.
function eventRole(event) {
  if (roleNames.includes(event.role)) return event.role
  if (!event.split) return undefined
  if (event.errorCode === 8) return 'initial'
  if (event.errorCode === 3) return 'unauthorized'
  if (event.outcome === 'accepted') return 'funded'
}

function eventFor(bundle, role) {
  return bundle?.transactions.find(event => eventRole(event) === role)
}

function nextRole() {
  return roleNames.find(role => (!archive || eventFor(archive.evidence, role)) && !eventFor(evidence, role))
}

function updateNetwork() {
  const activity = {ready: 'idle', running: 'validating', blocked: 'rejected',
    unauthorized: 'unauthorized', funded: 'funded'}[phase]
  network(activity)
  settlementNetwork(activity)
}

function setPhase(next) {
  phase = next
  scene(next === 'unauthorized' ? 'blocked' : next)
  updateNetwork()
  get('settlement').dataset.phase = next
  renderFlow()
}

function renderFlow() {
  const funded = phase === 'funded'
  const blocked = phase === 'blocked' || phase === 'unauthorized'
  const settled = evidence?.transactions.at(-1)
  const gateText = {ready: 'Checks each proposal', running: 'Checking proposal…',
    blocked: 'Japan’s minimum failed', unauthorized: 'Unapproved signer blocked', funded: 'All conditions met'}[phase]
  get('flow-mandates').textContent = evidence ? '3 signed deposits recorded' : 'Awaiting signed terms'
  get('flow-gate').textContent = gateText
  get('flow-escrow').textContent = funded ? `${money(settled.after.escrow)} locked` : '£0m committed'
  get('visual-state').textContent = phase === 'ready' ? 'Awaiting signed terms' : gateText
  flowButtons.forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.flow === selectedFlow))
  })
  const detail = get('flow-detail')
  if (selectedFlow === 'mandates') {
    detail.textContent = 'Japan, the UK and Singapore each sign their own rules and deposit their cap. Grid and capacity commitments carry separate signatures.'
  } else if (selectedFlow === 'gate') {
    detail.textContent = phase === 'unauthorized' ? 'The revised terms are valid. The signing key does not match the project mandate.'
      : blocked ? 'Japan requires at least £50m from each partner. Singapore offered £45m.'
        : funded ? 'The project signer and the same revised split satisfy the program.'
          : 'The program checks the exact joint proposal against the signed rules and funding.'
  } else {
    detail.textContent = funded ? 'The escrow now holds £200m. Each partner received any unused deposit back.'
      : 'The job receives funds only after every condition passes in the same transaction.'
  }
  if (settled && ((selectedFlow === 'gate' && (blocked || funded)) || (selectedFlow === 'escrow' && funded))) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'text-button'
    button.textContent = 'Open receipt ↗'
    button.addEventListener('click', () => inspect(settled))
    detail.append(button)
  }
}

flowButtons.forEach(button => button.addEventListener('click', () => {
  selectedFlow = button.dataset.flow
  renderFlow()
}))

function mark(node, outcome, text) {
  node.classList.remove('accepted', 'rejected')
  if (outcome) node.classList.add(outcome)
  if (text) node.textContent = text
}

function balanceRows(event) {
  if (!event) {
    for (const name of ['refundable', 'committed', 'refund']) {
      for (const side of ['before', 'after']) get(`${name}-${side}`).textContent = '—'
    }
    return
  }
  for (const side of ['before', 'after']) {
    const snapshot = event[side]
    get(`refundable-${side}`).textContent = money(snapshot.status === 'open' ? snapshot.escrow : 0)
    get(`committed-${side}`).textContent = money(snapshot.status === 'funded' ? snapshot.escrow : 0)
  }
  const ukWallet = partners.indexOf('United Kingdom')
  const returned = (event.after.wallets[ukWallet] - event.before.wallets[ukWallet]) / evidence.unitLamports
  get('refund-before').textContent = money(0)
  get('refund-after').textContent = money(Math.max(0, returned))
}

function escrow(event) {
  balanceRows(event)
  const funded = event?.after.status === 'funded'
  const state = get('escrow-state')
  const bar = get('escrow-bar')
  const amount = funded ? event.after.escrow : 0
  get('escrow-value').textContent = money(amount)
  mark(state, funded ? 'accepted' : event ? 'rejected' : null, funded ? 'Funded' : event ? 'Deal blocked' : 'Awaiting deal')
  bar.replaceChildren()
  bar.setAttribute('aria-label', `${money(amount)} of £200m committed`)
  if (funded) {
    const caption = get('escrow-caption')
    caption.textContent = 'All three contributions locked in one Solana transaction. Select a share to inspect it.'
    event.split.forEach((contribution, i) => {
      const item = document.createElement('button')
      item.type = 'button'
      item.style.flexGrow = String(contribution)
      item.title = `${partners[i]} · ${money(contribution)}`
      item.setAttribute('aria-label', item.title)
      item.addEventListener('click', () => {
        caption.textContent = `${partners[i]} committed ${money(contribution)} of its ${money(caps[i])} cap.`
      })
      bar.append(item)
    })
  } else {
    get('escrow-caption').textContent = event
      ? 'The deposits remain refundable after this rejection.'
      : noFunds
  }
}

function changeButton(text) {
  const arrow = document.createElement('span')
  arrow.ariaHidden = 'true'
  arrow.textContent = '→'
  get('run').replaceChildren(text, arrow)
}

function showEvidence(bundle) {
  evidence = bundle
  get('runtime-proof').textContent = bundle.network === 'local'
    ? `${archive ? 'Recorded local Solana run' : 'Local Solana VM'} · ${bundle.transactions.length} signed transactions`
    : `Solana devnet · ${bundle.transactions.length} signed transactions`
  get('scc-proof').textContent = 'Local harness signer · hardware attestation pending'
  get('verify').disabled = false
  get('download').disabled = false
  get('check-signer').disabled = false
  get('signer-detail').hidden = true
  get('verdict').textContent = ''
  get('proof-back').textContent = 'Back to the negotiation ↗'
  renderRunEvidence(get('live-evidence'), bundle, eventRole, inspect)
}

function stageNode(role, suffix) {
  return get(`${stages[role].prefix}-${suffix}`)
}

function renderDeal(role, event, advice) {
  const {outcome} = event
  mark(stageNode(role, 'card'), outcome)
  mark(stageNode(role, 'state'), outcome, outcome === 'accepted' ? 'Funded' : 'Rejected')
  const note = {
    initial: 'Singapore offered £45m. Japan requires at least £50m from each partner.',
    unauthorized: 'Solana rejected the unapproved key. The revised funding terms are valid.',
    funded: eventFor(evidence, 'unauthorized')
      ? 'Same funding terms. The approved project key commits all three contributions.'
      : advice?.message || 'The project signer commits all three contributions.',
  }
  stageNode(role, 'note').textContent = note[role]
  stageNode(role, 'log').hidden = false
  stages[role].fields?.forEach((field, i) => { get(field).textContent = money(event.split[i]) })
}

function showAdvice(advice) {
  if (!advice) return
  const first = eventFor(evidence, 'initial')?.split
  const revised = eventFor(evidence, 'unauthorized')?.split || eventFor(evidence, 'funded')?.split
  if (!first || !revised) return
  const model = advice.model === 'gpt-6.2-astra' ? 'GPT-6.2 Astra' : advice.model
  const changes = revised.map((amount, i) => amount - first[i])
  get('agent-credit').textContent = model || 'Deterministic planner'
  get('agent-shift').textContent = changes.flatMap((change, i) => change
    ? [`${partners[i]} ${change > 0 ? '+' : '−'}${money(Math.abs(change))}`] : []).join(' · ')
  get('agent-reason').textContent = advice.message
  get('agent-advice').hidden = false
}

function updateControls() {
  const role = nextRole()
  get('run').disabled = !role || automatic
  get('reset').disabled = automatic
  get('auto-run').disabled = automatic
  get('auto-run').hidden = Boolean(id)
  changeButton(role ? stages[role][archive ? 'playback' : 'label'] : 'Deal funded')
}

function reset() {
  id = undefined
  evidence = undefined
  selectedFlow = 'mandates'
  setPhase('ready')
  get('status').textContent = get('verdict').textContent = ''
  get('error').hidden = true
  get('runtime-proof').textContent = archive ? 'Recorded Solana run · Ready to play' : 'Local Solana VM · Awaiting run'
  get('scc-proof').textContent = 'Hardware signer enrollment pending'
  get('proof-back').textContent = 'Run the negotiation ↗'
  get('agent-advice').hidden = true
  renderRunEvidence(get('live-evidence'), undefined, eventRole, inspect)
  for (const key of ['verify', 'download', 'check-signer']) get(key).disabled = true
  get('signer-detail').hidden = true
  get('reset').hidden = true
  for (const role of roleNames) {
    stageNode(role, 'note').textContent = stages[role].note
    mark(stageNode(role, 'card'), null)
    mark(stageNode(role, 'state'), null, role === 'initial' ? 'Ready' : 'Pending')
    stageNode(role, 'log').hidden = true
    stages[role].fields?.forEach(field => { get(field).textContent = '—' })
  }
  escrow()
  updateControls()
}

get('reset').addEventListener('click', reset)

function archivedStage(role) {
  const selected = eventFor(archive.evidence, role)
  const end = archive.evidence.transactions.indexOf(selected) + 1
  return {id: 'recording', advice: archive.advice,
    evidence: {...archive.evidence, transactions: archive.evidence.transactions.slice(0, end)}}
}

async function advanceDeal() {
  const role = nextRole()
  if (!role) return false
  const before = phase
  const status = get('status')
  const error = get('error')
  const mode = get('mode').value
  setPhase('running')
  const step = {
    initial: 'Submitting signed terms and the first deal…',
    unauthorized: mode === 'ai' ? 'The model is revising the split for the signer test…' : 'Testing the revised split with an unapproved signer…',
    funded: 'Submitting the same terms with the project signer…',
  }
  status.textContent = archive ? 'Loading the recorded Solana decision…' : step[role]
  error.hidden = true
  get('run').disabled = get('reset').disabled = get('auto-run').disabled = true
  try {
    const result = archive ? archivedStage(role)
      : await request(stages[role].endpoint, {data: role === 'initial' ? {} : {id, mode}})
    const event = eventFor(result.evidence, role)
    if (!event) throw new Error('The response is missing the expected signed attempt.')
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      await new Promise(resolve => setTimeout(resolve, 320))
    }
    if (role === 'initial') id = result.id
    showEvidence(result.evidence)
    renderDeal(role, event, result.advice)
    showAdvice(result.advice)
    selectedFlow = role === 'funded' ? 'escrow' : 'gate'
    setPhase({initial: 'blocked', unauthorized: 'unauthorized', funded: 'funded'}[role])
    escrow(event)
    const model = result.advice?.model === 'gpt-6.2-astra' ? 'GPT-6.2 Astra' : result.advice?.model
    if (role === 'initial') status.textContent = 'First split blocked by the funding rule.'
    if (role === 'unauthorized') status.textContent = model
      ? `Revision by ${model}. Unapproved key rejected.` : 'Valid split. Unapproved key rejected.'
    if (role === 'funded') status.textContent = 'Approved key. All three contributions committed.'
    get('reset').hidden = false
    return true
  } catch (failure) {
    setPhase(before)
    status.textContent = ''
    error.textContent = failure.message
    error.hidden = false
    return false
  } finally {
    updateControls()
  }
}
get('run').addEventListener('click', advanceDeal)
get('auto-run').addEventListener('click', async () => {
  automatic = true
  try {
    while (nextRole()) {
      if (!await advanceDeal()) break
      if (nextRole()) await new Promise(resolve => setTimeout(resolve, 1650))
    }
  } finally {
    automatic = false
    updateControls()
  }
})

function inspect(event) {
  get('receipt-title').textContent = event.title
  get('receipt-signature').textContent = event.signature
  get('receipt-signer').textContent = event.signer || evidence.attestation.key
  get('receipt-outcome').textContent = event.error ? `Rejected · ${event.error}` : 'Accepted'
  get('receipt-escrow').textContent = money(event.after.status === 'funded' ? event.after.escrow : 0)
  get('receipt-logs').textContent = event.logs.join('\n')
  get('receipt').showModal()
}

for (const role of roleNames) {
  stageNode(role, 'log').addEventListener('click', () => inspect(eventFor(evidence, role)))
}

get('download').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(evidence, null, 2)], {type: 'application/json'}))
  const link = document.createElement('a')
  link.href = url
  link.download = 'hertfordshire-solana-evidence.json'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
})

get('verify').addEventListener('click', async () => {
  const currentEvidence = evidence
  const runId = id
  const verdict = get('verdict')
  get('verify').disabled = true
  verdict.textContent = archive ? 'Checking transaction signatures…' : 'Replaying signed transactions…'
  try {
    let message
    if (archive) {
      const {checkArchivedSignatures} = await import('./datacentre-proof.js')
      const count = await checkArchivedSignatures(currentEvidence)
      message = `${count} recorded transactions have valid signatures. Download to replay execution locally.`
    } else {
      const check = await request('verify', {data: {id: runId}})
      if (check.transactions !== currentEvidence.transactions.length) {
        throw new Error('The run changed. Verify the newly displayed receipts.')
      }
      message = `${check.transactions} transactions replayed with valid signatures.`
    }
    if (evidence === currentEvidence) verdict.textContent = message
  } catch (failure) {
    if (evidence === currentEvidence) verdict.textContent = failure.message
  } finally {
    if (evidence === currentEvidence) get('verify').disabled = false
  }
})

get('check-signer').addEventListener('click', async () => {
  const runId = id
  const button = get('check-signer')
  const detail = get('signer-detail')
  button.disabled = true
  detail.hidden = false
  detail.textContent = 'Checking the harness key on Solana devnet…'
  try {
    const {checkDevnetSigner} = await import('./solana.js')
    const {status, message, accountUrl, expectedAccountUrl} = await checkDevnetSigner(
      evidence.attestation.publicKeyHex, evidence.attestation.pin,
    )
    if (id !== runId) return
    detail.textContent = message
    if (accountUrl || expectedAccountUrl) {
      const link = document.createElement('a')
      link.className = 'text-button'
      link.href = accountUrl || expectedAccountUrl
      link.target = '_blank'
      link.rel = 'noopener noreferrer'
      link.textContent = ' Signer account on Explorer ↗'
      detail.append(link)
    }
    if (status === 'matched') get('scc-proof').textContent = 'Approved hardware signer verified'
  } catch {
    if (id === runId) detail.textContent = 'Devnet signer lookup unavailable.'
  } finally {
    if (id === runId) button.disabled = false
  }
})

get('devnet-form').addEventListener('submit', async event => {
  event.preventDefault()
  const form = event.currentTarget
  const output = get('devnet-result')
  const button = form.querySelector('button')
  const file = form.elements.evidence.files[0]
  const measurement = form.elements.measurement.value.trim().toLowerCase()
  if (!file || file.size > 200_000) {
    output.textContent = 'Select a PactVM evidence JSON file under 200 KB.'
    return
  }
  button.disabled = true
  output.textContent = 'Checking deployed code, signed proposals and attestation…'
  try {
    const {verifyDevnet} = await import('./pactvm-devnet.js')
    const result = await verifyDevnet(JSON.parse(await file.text()), measurement)
    output.textContent = result.state
    for (const [label, href] of result.links) {
      const link = document.createElement('a')
      link.href = href
      link.target = '_blank'
      link.rel = 'noopener noreferrer'
      link.textContent = label + ' ↗'
      output.append(link)
    }
  } catch (error) {
    output.textContent = error.message
  } finally {
    button.disabled = false
  }
})

showView()
renderFlow()
renderRunEvidence(get('live-evidence'), undefined, eventRole, inspect)
async function connect() {
  const legacy = new URLSearchParams(location.search).get('recording') === 'legacy'
  let options
  if (!legacy) {
    try {
      options = await request('options', {method: 'GET'})
    } catch {
      // A static host plays the captured run.
    }
  }
  if (options) {
    get('mode-label').hidden = !options.ai
  } else {
    const response = await fetch(legacy ? './datacentre-replay-legacy.json' : './datacentre-replay.json')
    if (!response.ok) throw new Error('The recorded Solana run is unavailable.')
    archive = await response.json()
    const hasSignerTest = Boolean(eventFor(archive.evidence, 'unauthorized'))
    get('signer-card').hidden = !hasSignerTest
    get('deal-grid').dataset.legacy = String(!hasSignerTest)
    get('verify').textContent = 'Verify transaction signatures'
    get('auto-run').textContent = 'Play recorded sequence'
    get('runtime-proof').textContent = 'Recorded Solana run · Ready to play'
  }
  updateControls()
}

connect().catch(error => {
  get('error').textContent = error.message
  get('error').hidden = false
})
