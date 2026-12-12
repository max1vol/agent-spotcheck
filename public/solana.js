// Read-only SCC Mode A lookup. The caller checks the receipt chain first.
// Never obtain trusted release measurements or platform pins from a run.
import {
  SOLANA_CONFIDENTIAL_COMPUTE_PROGRAM_ID as program,
  ATTESTED_SIGNER_ACCOUNT_SIZE, PublicKey, deriveSignerPda, derivePolicyRegistryPda,
  isAttestedSignerValid, parseAttestedSignerAccount
} from './scc-sdk.js'

const rpcUrl = 'https://api.devnet.solana.com'
const genesis = 'EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG'
const clockAddress = 'SysvarC1ock11111111111111111111111111111111'
const sysvarOwner = 'Sysvar1111111111111111111111111111111111111'
const loader = 'BPFLoaderUpgradeab1e11111111111111111111111'
const address = key => 'https://explorer.solana.com/address/' + key.toBase58() + '?cluster=devnet'
const programUrl = address(program)
const registry = derivePolicyRegistryPda()[0].toBase58()
const hex = bytes => Array.from(bytes,n => n.toString(16).padStart(2,'0')).join('')

async function rpc(method, params, signal) {
  const response = await fetch(rpcUrl, {
    method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({jsonrpc:'2.0',id:1,method,params}), signal,
    cache:'no-store', redirect:'error', credentials:'omit', referrerPolicy:'no-referrer'
  })
  if (!response.ok) throw new Error('RPC unavailable')
  const json = await response.json()
  if (json.jsonrpc !== '2.0' || json.id !== 1 || json.error || json.result == null)
    throw new Error('Invalid RPC response')
  return json.result
}

function decode(account, owner, length, executable=false) {
  if (account?.owner !== owner || account.executable !== executable ||
      !Array.isArray(account.data) || account.data[1] !== 'base64' ||
      typeof account.data[0] !== 'string' || account.data[0].length > 4096)
    throw new Error('Unexpected owner or encoding')
  const bytes = Uint8Array.from(atob(account.data[0]), c => c.charCodeAt(0))
  if (bytes.length !== length) throw new Error('Unsupported layout')
  return bytes
}

// These are account checks, not proof that a model's assessment was correct.
// The optional pin is for an independent operator checking a known build.
export async function checkDevnetSigner(publicKeyHex, pin=null) {
  const invalid = {status:'invalid',message:'Invalid Solana signer evidence.',programUrl}
  if (typeof publicKeyHex !== 'string' || !/^[0-9a-f]{64}$/.test(publicKeyHex)) return invalid
  const key = new PublicKey(Uint8Array.from(publicKeyHex.match(/../g),x=>parseInt(x,16)))
  if (!PublicKey.isOnCurve(key.toBytes())) return invalid
  const [pda,bump] = deriveSignerPda(key)
  let snapshot
  try {
    const signal = AbortSignal.timeout(10000)
    const [chain, accounts] = await Promise.all([
      rpc('getGenesisHash', [], signal),
      rpc('getMultipleAccounts', [
        [program.toBase58(), registry, clockAddress, pda.toBase58()],
        {encoding:'base64',commitment:'finalized'}
      ], signal)
    ])
    if (chain !== genesis) return invalid
    snapshot = accounts
  } catch {
    return {status:'unavailable',message:'Solana devnet unavailable. Attestation unchecked.',programUrl}
  }
  try {
    const slot = snapshot.context.slot
    if (!Number.isSafeInteger(slot) || slot <= 0 || !Array.isArray(snapshot.value) ||
        snapshot.value.length !== 4) return invalid
    const [verifier, policy, clock, signer] = snapshot.value
    const code = decode(verifier,loader,36,true)
    if (hex(code.subarray(0,4)) !== '02000000') return invalid
    const registryData = decode(policy,program.toBase58(),529)
    if (hex(registryData.subarray(0,8)) !== 'afb3b42c05a13ef0') return invalid
    const view = new DataView(decode(clock,sysvarOwner,40).buffer)
    const now = view.getBigInt64(32,true)
    if (view.getBigUint64(0,true) !== BigInt(slot) || now < 0n) return invalid
    if (Math.abs(Date.now()/1000 - Number(now)) > 180)
      return {status:'unavailable',message:'Devnet clock is stale or the device clock differs. Attestation unchecked.',programUrl}
    if (signer === null) return {status:'absent',slot,programUrl,expectedAccountUrl:address(pda),
      message:'No Solana attestation for this signing key. The receipts are locally signed.'}
    const bytes = decode(signer,program.toBase58(),ATTESTED_SIGNER_ACCOUNT_SIZE)
    const record = parseAttestedSignerAccount(bytes)
    if (record.bump !== bump || hex(record.signerPubkey) !== publicKeyHex ||
        record.registeredSlot > BigInt(slot)) return invalid
    const info = {slot,programUrl,accountUrl:address(pda)}
    if (record.expiresSlot === 0n || !isAttestedSignerValid(bytes,BigInt(slot),now))
      return {...info,status:'expired',message:'The signer record has expired or been revoked.'}
    const measurement = hex(record.measurement)
    if (![1,2,3,5].includes(record.enclaveType) || /^0+$/.test(measurement) ||
        pin?.platform !== record.enclaveType || pin?.measurement !== measurement)
      return {...info,status:'untrusted',message:'No matching trusted platform and workload measurement for this signer.'}
    return {...info,status:'matched',message:'Current devnet signer record matches the supplied workload and platform.',
      platform:record.enclaveType,measurement,expiresSlot:String(record.expiresSlot),
      expiresUnix:String(record.expiresUnixTimestamp)}
  } catch {
    return invalid
  }
}
