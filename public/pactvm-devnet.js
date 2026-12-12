import {PublicKey} from './scc-sdk.js'
import {checkDevnetSigner} from './solana.js'

const rpcUrl = 'https://api.devnet.solana.com'
const genesis = 'EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG'
const loader = 'BPFLoaderUpgradeab1e11111111111111111111111'
const programHash = '64c866db2824ee4982038cdb1f78c1e63cc6f021d2e70eee79d61588506d9e7e'
const binaryLength = 11320
const atFinality = {encoding: 'base64', commitment: 'finalized'}
const bytes = base64 => Uint8Array.from(atob(base64), char => char.charCodeAt(0))
const hex = array => Array.from(array, byte => byte.toString(16).padStart(2, '0')).join('')
const key = array => new PublicKey(array).toBase58()
const assert = (condition, message) => { if (!condition) throw new Error(message) }

async function rpc(method, params = []) {
  const response = await fetch(rpcUrl, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, cache: 'no-store',
    credentials: 'omit', redirect: 'error', signal: AbortSignal.timeout(12000),
    body: JSON.stringify({jsonrpc: '2.0', id: 1, method, params}),
  })
  assert(response.ok, 'Solana devnet is unavailable.')
  const result = await response.json()
  assert(result.jsonrpc === '2.0' && result.id === 1 && !result.error && result.result,
    'Solana devnet did not return evidence for this transaction.')
  return result.result
}

function accountData(account, owner) {
  assert(account?.owner === owner && account.data[1] === 'base64', 'unexpected Solana account owner or encoding')
  return bytes(account.data[0])
}

function readLength(data, cursor) {
  let length = 0
  for (let shift = 0; shift <= 14; shift += 7) {
    assert(cursor.offset < data.length, 'Short Solana transaction.')
    const byte = data[cursor.offset++]
    length |= (byte & 127) << shift
    if (byte < 128) return length
  }
  throw new Error('Invalid Solana length.')
}

function signedInstructions(encoded) {
  const raw = bytes(encoded)
  const signatureCount = raw[0]
  const message = raw.slice(1 + signatureCount * 64)
  const keyCount = message[3]
  assert(signatureCount > 0 && signatureCount < 128 && message[0] === signatureCount && keyCount < 128 &&
    keyCount >= signatureCount && message.length > 36 + keyCount * 32,
    'Unexpected transaction layout.')
  const account = index => key(message.slice(4 + index * 32, 36 + index * 32))
  const cursor = {offset: 36 + keyCount * 32}
  const count = readLength(message, cursor)
  assert(count > 0 && count <= 8, 'Unexpected number of Solana instructions.')
  const all = []
  for (let i = 0; i < count; i++) {
    const program = account(message[cursor.offset++])
    const accountCount = readLength(message, cursor)
    const accountIndices = message.slice(cursor.offset, cursor.offset + accountCount)
    assert(accountIndices.length === accountCount && accountIndices.every(index => index < keyCount),
      'Unexpected Solana accounts.')
    cursor.offset += accountCount
    const dataSize = readLength(message, cursor)
    const data = message.slice(cursor.offset, cursor.offset + dataSize)
    assert(data.length === dataSize, 'Short Solana instruction.')
    cursor.offset += dataSize
    all.push({program, data, accounts: Array.from(accountIndices, account),
      signers: Array.from(accountIndices, index => index < signatureCount)})
  }
  assert(cursor.offset === message.length, 'Unexpected extra Solana instruction data.')
  return all
}

function matchProposal(encoded, program, addresses, harness, split) {
  const all = signedInstructions(encoded)
  const {program: called, data, accounts, signers} = all[0]
  assert(all.length === 1 && called === program && accounts.length === 10,
    'The proposal does not invoke the expected strict PactVM instruction.')
  const expected = [addresses.job, addresses.contractor, harness, addresses.Japan,
    addresses.UK, addresses.Singapore, addresses.grid, addresses.capacity]
  assert(expected.every((address, index) => address === accounts[index]) &&
    [1, 2, 6, 7].every(index => signers[index]), 'The proposal does not bind the expected job and signers.')
  assert(data.length === 20 && data[0] === 2, 'Invalid booking instruction.')
  const layout = new DataView(data.buffer)
  const shares = [4, 6, 8].map(offset => layout.getUint16(offset, true))
  assert(layout.getUint16(1, true) === 200 && shares.every((share, index) => share === split[index]),
    'The signed contributions do not match the proposed split.')
  assert(layout.getUint8(3) === 3 && layout.getUint16(10, true) === 30 && layout.getUint32(12, true) === 20290630 &&
    layout.getUint16(16, true) === 6 && layout.getUint16(18, true) === 10,
    'The signed proposal differs from the agreed quote.')
  return data.slice(1)
}

export async function verifyDevnet(bundle, measurement) {
  const {version, network, status, program, addresses, harness, platform, transactions} = bundle
  assert(version === 1 && network === 'devnet' && status === 'complete', 'Select a complete PactVM devnet evidence file.')
  assert(/^[a-f0-9]{96}$/.test(measurement), 'Enter the independently approved 96-character workload measurement.')
  assert([1, 2, 3, 5].includes(platform), 'Unsupported Confidential Compute platform.')
  const quote = {total: 200, grid_mw: 30, grid_ready: 20290630, reserved_mw: 6, reserved_years: 10}
  assert(Object.entries(quote).every(([name, value]) => bundle.quote?.[name] === value),
    'The evidence file differs from the agreed quote.')
  const job = addresses.job
  assert(await rpc('getGenesisHash') === genesis, 'Unexpected Solana cluster.')
  const accounts = await rpc('getMultipleAccounts', [[program, job], atFinality])
  const [deployed, escrowAccount] = accounts.value
  const reference = accountData(deployed, loader)
  assert(deployed.executable && reference.length === 36 && new DataView(reference.buffer).getUint32(0, true) === 2,
    'Unexpected deployed program account.')
  const [{value: storage}, rent] = await Promise.all([
    rpc('getAccountInfo', [key(reference.slice(4)), atFinality]),
    rpc('getMinimumBalanceForRentExemption', [320, {commitment: 'finalized'}]),
  ])
  const storedBytes = accountData(storage, loader)
  assert(storedBytes.length >= 45 + binaryLength &&
    new DataView(storedBytes.buffer).getUint32(0, true) === 3 && storedBytes[12] === 0,
    'Public PactVM proof requires an immutable program.')
  const digest = await crypto.subtle.digest('SHA-256', storedBytes.slice(45, 45 + binaryLength))
  assert(hex(new Uint8Array(digest)) === programHash && storedBytes.slice(45 + binaryLength).every(n => n === 0),
    'Deployed code does not match the demo’s verified program.')
  const escrow = accountData(escrowAccount, program)
  const state = new DataView(escrow.buffer)
  const funded = [228, 230, 232].map(offset => state.getUint16(offset, true))
  assert(escrow.length === 320 && escrow[0] === 2 && state.getUint16(225, true) === 200 &&
    funded[0] === 80 && funded[1] === 70 && funded[2] === 50 &&
    escrowAccount.lamports - rent === 200_000_000, 'Project escrow does not hold the agreed £200m demo split.')
  const signingBytes = escrow.slice(129, 161)
  assert(key(signingBytes) === harness && escrow[161] === platform &&
    hex(escrow.slice(162, 210)) === measurement, 'The job does not pin this signer and approved workload.')
  for (const [index, country] of ['Japan', 'UK', 'Singapore'].entries()) {
    assert(key(escrow.slice(1 + index * 32, 33 + index * 32)) === addresses[country],
      'The evidence lists a different partner wallet.')
    const offset = 210 + index * 5
    assert(state.getUint16(offset, true) === [80, 75, 50][index] &&
      state.getUint16(offset + 2, true) === [50, 0, 0][index] && escrow[offset + 4] === index,
      'The on-chain mandates differ from the agreed consortium rules.')
  }
  for (const [name, offset] of [['contractor', 97], ['grid', 244], ['capacity', 276]]) {
    assert(key(escrow.slice(offset, offset + 32)) === addresses[name],
      'The evidence lists a different provider signer.')
  }

  const steps = [transactions.setup, transactions.blocked, transactions.funded]
  assert(new Set(steps.map(step => step.signature)).size === 3, 'The evidence reuses a transaction.')
  const [setup, rejected, accepted, record] = await Promise.all([
    ...steps.map(step => rpc('getTransaction', [step.signature, atFinality])),
    checkDevnetSigner(hex(signingBytes), {platform, measurement}),
  ])
  for (const [index, txn] of [setup, rejected, accepted].entries()) {
    assert(txn.transaction[0] === steps[index].transaction && txn.slot === steps[index].slot,
      'The recorded transaction differs from the public ledger.')
  }
  const error = rejected.meta.err?.InstructionError
  const deployedSlot = new DataView(storedBytes.buffer).getBigUint64(4, true)
  assert(deployedSlot < BigInt(setup.slot) && !setup.meta.err && error?.[0] === 0 &&
    error[1]?.Custom === 8 && !accepted.meta.err &&
    setup.slot <= rejected.slot && rejected.slot <= accepted.slot, 'The public transactions do not show the agreed sequence.')
  const init = signedInstructions(setup.transaction[0])[1]
  assert(init?.program === program && init.accounts[0] === job && init.signers[0] &&
    init.data.length === 274 && init.data[0] === 0 &&
    hex(init.data.slice(1, 210)) === hex(escrow.slice(1, 210)) &&
    hex(init.data.slice(210)) === hex(escrow.slice(244, 308)), 'Setup does not initialize the funded job.')
  matchProposal(rejected.transaction[0], program, addresses, harness, [80, 75, 45])
  const acceptedDeal = matchProposal(accepted.transaction[0], program, addresses, harness, funded)
  assert(hex(acceptedDeal) === hex(escrow.slice(225, 244)), 'Escrow differs from the accepted proposal.')
  assert(record.status === 'matched', record.message)
  return {
    state: 'Approved hardware signer verified on Solana devnet',
    links: [['Rejected proposal', transactions.blocked.signature], ['Funded proposal', transactions.funded.signature]]
      .map(([label, signature]) => [label, 'https://explorer.solana.com/tx/' + encodeURIComponent(signature) + '?cluster=devnet'])
      .concat([['Harness attestation', record.accountUrl]]),
  }
}
