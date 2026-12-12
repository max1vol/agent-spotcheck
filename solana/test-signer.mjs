// Offline RPC fixtures only. The synthetic signer below has no hardware proof.
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {checkDevnetSigner} from '../public/solana.js'
import {deriveSignerPda,PublicKey} from '../public/scc-sdk.js'

const program = 'EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh'
const genesis = 'EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG'
const sampleKey = 'd75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a'
const [pda,bump] = deriveSignerPda(new PublicKey(Buffer.from(sampleKey,'hex')))
const pin = {platform:3,measurement:'a1'.repeat(32)+'00'.repeat(16)}
const slot = 123456
const now = BigInt(Math.floor(Date.now()/1000))
const account = (owner,data,executable=false)=>({owner,executable,data:[data.toString('base64'),'base64']})

function fixture() {
  const programData = Buffer.alloc(36)
  programData.writeUInt32LE(2)
  const registry = Buffer.alloc(529)
  registry.write('afb3b42c05a13ef0','hex')
  const clock = Buffer.alloc(40)
  clock.writeBigUInt64LE(BigInt(slot))
  clock.writeBigInt64LE(now,32)
  const signer = Buffer.alloc(154)
  signer.write('2bff7228e91c7fee','hex')
  signer.write(sampleKey,8,'hex')
  signer[40] = 3
  signer.write(pin.measurement,41,'hex')
  signer.writeBigUInt64LE(BigInt(slot-1),129)
  signer.writeBigUInt64LE(BigInt(slot),137)
  signer[145] = bump
  signer.writeBigInt64LE(now+60n,146)
  return {signer,clock,slot,chain:genesis,owner:program,registry,programData}
}

function mockRPC(t) {
  const f = fixture()
  const calls = []
  t.mock.method(globalThis,'fetch',async(url,options)=>{
    const {method,params} = JSON.parse(options.body)
    calls.push({url,method,params})
    if (f.offline) throw new Error('disconnected')
    const result = method==='getGenesisHash' ? f.chain : {context:{slot:f.slot},value:[
      account('BPFLoaderUpgradeab1e11111111111111111111111',f.programData,true),
      account(program,f.registry),
      account('Sysvar1111111111111111111111111111111111111',f.clock),
      f.signer && account(f.owner,f.signer)
    ]}
    return Response.json({jsonrpc:'2.0',id:1,result})
  })
  return {f,calls}
}

test('only devnet reads, no payloads, no trust from an unpinned record',async t=>{
  const {f,calls} = mockRPC(t)
  assert.equal((await checkDevnetSigner(sampleKey)).status,'untrusted')
  assert.deepEqual(calls.map(x=>x.method),['getGenesisHash','getMultipleAccounts'])
  assert.ok(calls.every(x=>x.url==='https://api.devnet.solana.com'))
  assert.deepEqual(calls[1].params,[[program,'2FX8HZqEXr7x8kHzkhy4KPUuViVt9M6xqhFTB12jaDUf',
    'SysvarC1ock11111111111111111111111111111111',pda.toBase58()],{commitment:'finalized',encoding:'base64'}])
  assert.equal((await checkDevnetSigner(sampleKey,pin)).status,'matched')
  assert.equal((await checkDevnetSigner(sampleKey,{...pin,platform:1})).status,'untrusted')
  assert.equal((await checkDevnetSigner(sampleKey,{...pin,measurement:'c1'.repeat(48)})).status,'untrusted')
  f.signer[40]=255
  assert.equal((await checkDevnetSigner(sampleKey,{...pin,platform:255})).status,'untrusted')
})

test('reject missing signer, unrecognized chain, malformed accounts and key substitution',async t=>{
  const {f,calls}=mockRPC(t)
  assert.equal((await checkDevnetSigner('invalid')).status,'invalid')
  assert.equal(calls.length,0)
  f.signer=null
  const absent = await checkDevnetSigner(sampleKey,pin)
  assert.equal(absent.status,'absent')
  assert.equal(absent.expectedAccountUrl,'https://explorer.solana.com/address/'+pda.toBase58()+'?cluster=devnet')
  assert.equal(absent.accountUrl,undefined)
  const invalid = [
    x=>x.chain='other', x=>x.owner='other', x=>x.slot++, x=>x.programData[0]++,
    x=>x.registry[0]++, x=>x.signer[0]++, x=>x.signer[8]++, x=>x.signer[145]++,
    x=>x.signer=x.signer.subarray(0,146), x=>x.signer.writeBigUInt64LE(BigInt(slot+1),129)
  ]
  for (const edit of invalid) {
    Object.assign(f,fixture())
    edit(f)
    assert.equal((await checkDevnetSigner(sampleKey,pin)).status,'invalid',String(edit))
  }
})

test('inclusive slot, exclusive Unix deadline, revocation, stale clock and offline RPC',async t=>{
  const {f}=mockRPC(t)
  const status=async()=>(await checkDevnetSigner(sampleKey,pin)).status
  assert.equal(await status(),'matched')
  f.signer.writeBigInt64LE(now,146)
  assert.equal(await status(),'expired')
  f.signer.writeBigInt64LE(now+1n,146)
  f.signer.writeBigUInt64LE(BigInt(slot-1),137)
  assert.equal(await status(),'expired')
  f.signer.writeBigUInt64LE(0n,137)
  assert.equal(await status(),'expired')
  f.clock.writeBigInt64LE(now-600n,32)
  assert.equal(await status(),'unavailable')
  f.offline=true
  assert.equal(await status(),'unavailable')
})
