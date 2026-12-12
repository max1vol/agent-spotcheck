// Synthetic devnet snapshots exercise discovery only. They cannot attest a workload.
import {test} from 'node:test'
import assert from 'node:assert/strict'

const program = 'EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh'
const genesis = 'EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG'
const slot = 300000
// Fixed PDAs for the GCP policy, tenant and a synthetic key ID hash of 32 × 0x07.
const backend = 'BpYCyHRiF2UPVtsPfRbjUeF29PZea9JBhjMuNHjx8mXw'
const tenant = '48v7iezNMhDq8zswCejXnnM2BtSevvF5pNg4ayUujmRn'
const jwks = '6DK6vXUaDfK2ikra7SnLDdh4qJ24PRzfHZUKhC4dwjo8'

function fixture() {
  const clock = Buffer.alloc(40)
  clock.writeBigUInt64LE(BigInt(slot))
  clock.writeBigInt64LE(BigInt(Math.floor(Date.now()/1000)),32)
  const policy = Buffer.alloc(398)
  policy.write('63f0d2b90f854518','hex')
  policy[8] = 3
  policy.writeUInt32LE(1,9)
  policy.fill(0xa1,13,45) // SHA-256 image digest followed by 16 zero bytes
  policy[397] = 253
  const scope = Buffer.alloc(299)
  scope.write('714ed9210d3f7297','hex')
  scope[8] = scope.write('aud',9)
  scope[137] = scope.write('sub',138)
  scope[298] = 254
  const key = Buffer.alloc(574)
  key.write('72589ae96ec0b118','hex')
  key.fill(7,8,40)
  key.writeUInt32LE(65537,296)
  key.writeBigUInt64LE(BigInt(slot-216000),564) // oldest accepted key
  key[573] = 255
  return {chain:genesis,clock,policy,scope,key}
}

function mockRPC(t,f) {
  const account = (bytes,owner=program,executable=false) =>
    bytes && {owner,executable,data:[bytes.toString('base64'),'base64']}
  const code = Buffer.alloc(36)
  code.writeUInt32LE(2)
  const accounts = {
    [program]:account(code,'BPFLoaderUpgradeab1e11111111111111111111111',true),
    SysvarC1ock11111111111111111111111111111111:account(f.clock,'Sysvar1111111111111111111111111111111111111'),
    [backend]:account(f.policy), [tenant]:account(f.scope), [jwks]:account(f.key)
  }
  const calls = []
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    const {method,params} = JSON.parse(options.body)
    calls.push({url,method,params})
    const result = method === 'getGenesisHash' ? f.chain :
      method === 'getProgramAccounts' ? {context:{slot},value:f.key ? [{pubkey:jwks}] : []} :
      {context:{slot},value:params[0].map(address=>accounts[address] ?? null)}
    return Response.json({jsonrpc:'2.0',id:1,result})
  })
  return calls
}

for (const [name,edit,exit,message] of [
  ['candidate records at the freshness boundary',()=>{},0,/Records present. Confirm image/],
  ['missing backend',f=>f.policy=null,1],
  ['nonzero image padding',f=>f.policy[45]=1,1],
  ['missing tenant',f=>f.scope=null,1],
  ['no keys',f=>f.key=null,1],
  ['key one slot too old',f=>f.key.writeBigUInt64LE(BigInt(slot-216001),564),1],
  ['revoked key',f=>f.key[572]=1,1],
  ['malformed tenant',f=>f.scope[8]=0,2,/Invalid tenant policy/],
  ['substituted key ID',f=>f.key[8]++,2,/Invalid key account/],
  ['wrong cluster',f=>f.chain='other',2,/Wrong cluster/]
]) test(name,async t=>{
  const f = fixture()
  edit(f)
  const calls = mockRPC(t,f)
  const output = []
  for (const method of ['log','error']) t.mock.method(console,method,(...args)=>output.push(args.join(' ')))
  // The CLI runs at import time. Give each fixture a fresh module and restore the runner's exit code.
  const previous = process.exitCode
  try {
    process.exitCode = undefined
    await import('./enrollment.mjs?fixture='+encodeURIComponent(name))
    assert.equal(process.exitCode,exit,output.join('\n'))
  } finally {
    process.exitCode = previous
  }
  assert.match(output.join('\n'),message ?? /prerequisites missing/)
  assert.ok(calls.every(c=>c.url==='https://api.devnet.solana.com'))
  assert.deepEqual(calls.map(c=>c.method),f.chain===genesis
    ? ['getGenesisHash','getProgramAccounts','getMultipleAccounts'] : ['getGenesisHash'])
  if (f.chain===genesis) {
    assert.equal(calls[1].params[1].commitment,'finalized')
    assert.equal(calls[2].params[1].commitment,'finalized')
    assert.equal(calls[2].params[1].minContextSlot,slot)
  }
})
