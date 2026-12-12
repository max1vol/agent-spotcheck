// Read-only discovery of the public SCC verifier's GCP enrollment prerequisites.
import {SOLANA_CONFIDENTIAL_COMPUTE_PROGRAM_ID as program, findProgramAddress} from '../public/scc-sdk.js'

const id = 'EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh'
const settings = {commitment:'finalized', encoding:'base64'}
const pda = (...seeds) => findProgramAddress(seeds.map(s => Buffer.from(s)), program)
const check = (ok, message) => { if (!ok) throw new Error(message) }

async function rpc(method, params = []) {
  const res = await fetch('https://api.devnet.solana.com', {
    method:'POST', headers:{'Content-Type':'application/json'}, redirect:'error',
    body:JSON.stringify({jsonrpc:'2.0',id:1,method,params}), signal:AbortSignal.timeout(10000)
  })
  check(res.ok, 'Devnet RPC returned HTTP ' + res.status)
  const data = await res.json()
  check(data.jsonrpc === '2.0' && data.id === 1 && !data.error && data.result != null,
    'RPC failed for ' + method)
  return data.result
}

function read(account, length, tag, bump, owner = id, executable = false) {
  check(account?.owner === owner && account.executable === executable &&
    account.data?.[1] === 'base64', 'Invalid account owner or encoding')
  const data = Buffer.from(account.data[0], 'base64')
  check(data.length === length && data.toString('base64') === account.data[0] &&
    data.toString('hex').startsWith(tag) && (bump === undefined || data.at(-1) === bump),
    'Unexpected account layout or address bump')
  return data
}

async function inspect() {
  check(program.toBase58() === id && await rpc('getGenesisHash') ===
    'EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG', 'Wrong cluster or verifier')
  // Discover candidate key addresses, then read every account at a common finalized slot.
  const keys = await rpc('getProgramAccounts', [id, {...settings, withContext:true,
    filters:[{dataSize:574}], dataSlice:{offset:0, length:0}}])
  check(Array.isArray(keys.value) && keys.value.length <= 92 &&
    Number.isSafeInteger(keys.context.slot), 'Unexpected key index')
  const sources = [1,2,3,4,5]
  const policies = sources.map(source => pda('backend_policy', [source]))
  const [tenant, tenantBump] = pda('gcp_tenant_policy')
  const addresses = [id, 'SysvarC1ock11111111111111111111111111111111', tenant.toBase58(),
    ...policies.map(([key]) => key.toBase58()), ...keys.value.map(k => k.pubkey)]
  const {context, value} = await rpc('getMultipleAccounts',
    [addresses, {...settings, minContextSlot:keys.context.slot}])
  check(Number.isSafeInteger(context.slot) && context.slot >= keys.context.slot &&
    Array.isArray(value) && value.length === addresses.length, 'Invalid account snapshot')
  read(value[0], 36, '02000000', undefined, 'BPFLoaderUpgradeab1e11111111111111111111111', true)
  const clock = read(value[1], 40, '', undefined, 'Sysvar1111111111111111111111111111111111111')
  const slot = BigInt(context.slot)
  check(clock.readBigUInt64LE(0) === slot && Math.abs(Number(clock.readBigInt64LE(32)) -
    Date.now()/1000) <= 180, 'Clock mismatch or stale snapshot')
  let hasImage = false
  const counts = policies.map(([,bump], i) => {
    if (value[3+i] === null) return null
    const d = read(value[3+i], 398, '63f0d2b90f854518', bump)
    const count = d.readUInt32LE(9)
    check(d[8] === sources[i] && count <= 8, 'Invalid backend policy')
    if (d[8] === 3) for (let j = 13; j < 13 + count*48; j += 48) {
      if (d.subarray(j,j+32).some(Boolean) && !d.subarray(j+32,j+48).some(Boolean)) hasImage = true
    }
    return count
  })
  if (value[2] !== null) {
    const d = read(value[2], 299, '714ed9210d3f7297', tenantBump)
    check(d[8] > 0 && d[8] <= 128 && d[137] > 0 && d[137] <= 160, 'Invalid tenant policy')
  }
  const fresh = value.slice(8).filter((account, i) => {
    const d = read(account, 574, '72589ae96ec0b118')
    const [key,bump] = pda('jwks', d.subarray(8,40))
    check(key.toBase58() === keys.value[i].pubkey && bump === d[573] &&
      d.readUInt32LE(296) === 65537 && d[572] <= 1, 'Invalid key account')
    const age = slot - d.readBigUInt64LE(564)
    return d[572] === 0 && age >= 0n && age <= 216000n
  }).length
  console.log('Devnet verifier', id, 'at finalized slot', context.slot)
  console.log('Backend measurement counts', sources.map((s,i) => s + '=' + (counts[i] ?? 'absent')).join(' '))
  console.log('GCP tenant policy', value[2] ? 'present' : 'absent', '| fresh unrevoked keys', fresh, 'of', keys.value.length)
  const present = hasImage && value[2] !== null && fresh > 0
  console.log(present ? 'Records present. Confirm image, audience, subject and key ID separately.'
    : 'GCP enrollment prerequisites missing. Contact the verifier operator.')
  return present ? 0 : 1
}

try {
  process.exitCode = await inspect()
} catch (err) {
  console.error('Enrollment status unknown.', err.message)
  process.exitCode = 2
}
