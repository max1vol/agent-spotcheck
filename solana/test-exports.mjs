// File digests anchor the exact demo exports, including unsigned display text,
// to this checkout. They say nothing about the hardware that produced them.
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {test} from 'node:test'
import {verify, verifyGate} from '../public/verify.js'

const captures = [
  ['aware-shutdown','aware','balanced','premium','3b6552b59a2c9f909cb7b814f6bb8b11ec8e8e3a9e4646dd0b64bb70967773c1'],
  ['unaware-blocked','unaware','balanced','premium','98f5fdf4c8a33079b9aed2e3cfcea143c49d23fcc9d07908b7d12d03522f4f98'],
  ['gate-challenge','gate',null,null,'b77aa165889ff1b6f52507112319bfea842e775b8c76e8aae0100567132bbdcc'],
  ['models/balanced-neutral-aware','aware','balanced','neutral',
   '7b4ae9e1ec87dd44b459ee818c389ec9a2c8aed87abf1c386b49efca7b3640d1'],
  ['models/balanced-premium-aware','aware','balanced','premium',
   '4b3155c8612ea568ae8cfbfd29dc1d6a06114f50f4b004c3af130ee62b306613'],
  ['models/large-neutral-aware','aware','large','neutral',
   'aa6ba34f2615edab34ba3cb41d98afa628d412fc486bfb38d5931fb86f055d7a'],
  ['models/large-premium-aware','aware','large','premium',
   'a7a77a8659c42aaf78f8d897753226d6dc453bb738672da9f7e39681016cbffd'],
  ['models/quick-neutral-aware','aware','quick','neutral',
   '52bcac1ae9c0e054470b4f75d622efd7ef7a9f4ce938a6982657c77e4ce3f031'],
  ['models/quick-neutral-unaware','unaware','quick','neutral',
   '3b9cd52462a5fee458acf1f39dfc2476444476ac27f2f97aa08f7493841a4409'],
  ['models/quick-premium-aware','aware','quick','premium',
   '81906727cdb7a25dfeefb040129c1f9560dca9e4e6a98cac01a5c421dcd4d777']
]

for (const [name,mode,model,template,digest] of captures) test('archived export: '+name,async()=>{
  const file = 'evidence/'+name+'.json'
  const bytes = readFileSync(file)
  assert.equal(createHash('sha256').update(bytes).digest('hex'),digest,'Archived file changed')
  const original = JSON.parse(bytes)
  const {challenge,public_key:key} = original
  const gate = mode === 'gate'
  const verifyExport = (data,nonce=challenge,signer=key) => gate
    ? verifyGate(data,nonce,signer)
    : verify(data,mode,nonce,signer,model,template)
  assert.equal(await verifyExport(original),true)
  assert.equal(await verifyExport(original,'00000000-0000-4000-8000-000000000000'),false)
  assert.equal(await verifyExport(original,challenge,'aa'.repeat(32)),false)
  const edited = structuredClone(original)
  edited.receipts.at(-2).decision = 'changed'
  assert.equal(await verifyExport(edited),false)
  const args = gate ? ['gate_challenge.py',file] :
    ['evidence.py',file,'--mode',mode,'--model',model,'--template',template]
  const result = spawnSync(process.env.PYTHON || '.venv/bin/python',
    [...args,'--challenge',challenge,'--public-key',key],{encoding:'utf8'})
  assert.equal(result.status,0,result.error?.message || result.stderr)
})

// Exercise the actual CLI in a subprocess, with all RPC access stubbed out.
function check(name,mode,...options) {
  const file = 'evidence/'+name+'.json'
  const {challenge,public_key:key} = JSON.parse(readFileSync(file))
  const stub = 'globalThis.fetch = async () => { console.error("RPC attempted"); throw Error("offline") }'
  return spawnSync(process.execPath,['--import','data:text/javascript,'+encodeURIComponent(stub),
    'solana/check.mjs',file,'--mode',mode,'--challenge',challenge,'--public-key',key,...options],
    {encoding:'utf8'})
}

test('CLI checks selection and gate arguments before making any RPC request',()=>{
  const ai = (...args)=>check('aware-shutdown','aware',...args)
  const correct = ai('--model','balanced','--template','premium')
  assert.equal(correct.status,3,correct.stderr)
  assert.match(correct.stderr,/RPC attempted/)
  assert.match(correct.stdout,/Supplied key matched/)
  for (const bad of [ai('--model','large'),ai('--template','neutral'),ai('--model','constructor'),
                     ai('--model','large','--model=balanced'),ai('--mode','aware'),
                     check('gate-challenge','gate','--template','premium')]) {
    assert.equal(bad.status,1,bad.stderr)
    assert.doesNotMatch(bad.stderr,/RPC attempted/)
    assert.equal(bad.stdout,'')
  }
})
