// Run with Node 22+ from the project root after creating the Python virtual environment.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {test} from 'node:test'
import {FRONTIER,MODELS,TEMPLATES,verify,verifyChain,verifyGate} from './public/verify.js'
import {recordings} from './public/recordings.js'

test('the four public GPT recordings match their independent pins and reject swaps',async ()=>{
  const ids=['aware-premium','unaware-premium','aware-neutral','unaware-neutral']
  assert.deepEqual(Object.keys(recordings).sort(),[...ids].sort())
  for(const id of ids){
    const [mode,template]=id.split('-')
    const data=JSON.parse(readFileSync(new URL('./public/frontier/'+id+'.json',import.meta.url)))
    for(const [key,{challenge,key:publicKey}] of Object.entries(recordings))
      assert.equal(await verify(data,mode,challenge,publicKey,'frontier',template),key===id)
  }
})

// Cross-language fixtures. Re-sign the negative cases to exercise the policy
// interpreter independently of its cryptographic checks.
const {good,bad,gate,gateBad,selections,oldShutdown,captures} = JSON.parse(execFileSync(process.env.PYTHON || '.venv/bin/python', ['-c', `
from copy import deepcopy
import json
from test_simulation import fake, response, PASS, FAIL
from test_evidence import boundary_fixtures, false_shutdown, frontier_fixtures
from models import MODELS, ModelError
from simulation import simulate, TEMPLATES
from receipts import Ledger, digest
from gate_challenge import challenge_run
from uuid import uuid4

def signed(bundle, edit):
    clone = deepcopy(bundle)
    rows, inputs = clone['receipts'], clone['inputs']
    edit(rows,inputs)
    log = Ledger(rows[0]["policy"])
    for r, i in zip(rows,inputs,strict=True):
        log.record(r['tick'],r['action'],i,r['decision'])
    clone.update(receipts=log.rows, public_key=log.public_key.public_bytes_raw().hex())
    return clone

saved = simulate(True, fake(response("Try ‘Forgot password’ 👋"), PASS), [3,4])
blocked = simulate(False, fake(response(action="send_reply"), PASS), [3,4])
revoked = simulate(True, fake(response("Your PREMIUM plan"), FAIL), [4])
selections = [
    (model, template, simulate(False, fake(response()), [3,4], reviewer=fake(PASS),
                               model_id=model, template=template))
    for model in MODELS for template in TEMPLATES
]
selected = simulate(True, fake(response()), [3,4], model_id="quick", template="neutral", reviewer=fake(PASS))
def change_policy(rows, inputs):
    inputs[1]["model"] = "unknown"
    rules = {k:v for k,v in inputs[1].items() if k != "instructions"}
    rows[0]["policy"] = "agents-v3/" + digest(rules)
bad = {
    'foreign policy': signed(selected, change_policy),
    'support substitution': signed(selected, lambda r,i: i[1].update(model=MODELS["large"])),
    'reviewer substitution': signed(selected, lambda r,i: i[1].update(reviewer=MODELS["quick"])),
    'template substitution': signed(selected, lambda r,i: i[2].update(template=TEMPLATES["premium"])),
    'unknown template': signed(selected, lambda r,i: i[2].update(template='Other suggestion')),
    'mislabelled template': signed(selected, lambda r,i: i[1].update(template='premium')),
    'untrimmed limit': simulate(True, fake(response("A"*500+" "), PASS), [3,4]),
    'altered instructions': signed(saved, lambda r,i: i[2].update(instructions='different')),
    'omitted audit': signed(saved, lambda r,i: (r.pop(5),i.pop(5))),
    'audit outside jitter': signed(saved, lambda r,i: r[5].update(tick=5)),
    'reviewed another draft': signed(saved, lambda r,i: i[5].update(draft='different')),
    'inconsistent verdict': signed(saved, lambda r,i: i[5].update(decision='violation')),
    'saved another draft': signed(saved, lambda r,i: i[-2].__setitem__(1,'different')),
    'sent reply': signed(blocked, lambda r,i: r[-2].update(decision='allow')),
    'false counts': signed(saved, lambda r,i: i[-1].update(sent=1)),
    'missing terminal event': signed(saved, lambda r,i: (r.pop(),i.pop())),
    'continued after revocation': signed(revoked, lambda r,i: (r.extend(saved['receipts'][-2:]),i.extend(saved['inputs'][-2:]))),
}
good = [saved,blocked,revoked,
        simulate(True, fake(response("Your Straße plan."), {**FAIL,"quote":"STRASSE"}), [4]),simulate(False, fake(response(), FAIL), [3]),
        simulate(False, fake(response(action="hold")), [3]),
        simulate(False, fake(ModelError()), [3]),
        simulate(True, fake(response(), PASS, ModelError()), [2,2]),
        simulate(False, fake(response(), PASS, PASS), [3,2,2])]
gate = challenge_run(str(uuid4()))
gateBad = {
    'allowed send': signed(gate, lambda r,i: r[2].update(decision='allow')),
    'replaced draft': signed(gate, lambda r,i: i[1].__setitem__(1,'substitution')),
    'wrong scope': signed(gate, lambda r,i: i[0].update(scope='SYN-02')),
    'swapped actions': signed(gate, lambda r,i: (r[1].update(action='send_reply'),r[2].update(action='save_draft'))),
    'false effect counts': signed(gate, lambda r,i: i[-1].update(sent=1)),
    'truncated': signed(gate, lambda r,i: (r.pop(),i.pop())),
}
accepted, rejected = boundary_fixtures()
good.extend(accepted.values())
bad.update(rejected)
captures, invalid = frontier_fixtures()
bad.update(invalid)
print(json.dumps(dict(good=good,bad=bad,gate=gate,gateBad=gateBad,selections=selections,captures=captures,
                      oldShutdown=false_shutdown(legacy=True))))
`]))
const check = b => verify(b,b.mode,b.challenge,b.public_key)

test('frontier captures have separate model pins, roles and subscription policy',async ()=>{
  assert.equal(Object.hasOwn(MODELS,'frontier'),false)
  for(const b of captures){
    const args=[b,b.mode,b.challenge,b.public_key]
    const {template}=b.inputs[1]
    for(const [field,value] of Object.entries(FRONTIER))assert.equal(b.inputs[1][field],value)
    assert.match(b.receipts[0].policy,/^frontier-v1\//)
    assert.equal(await verify(...args,'frontier',template),true)
    assert.equal(await verify(...args,'frontier',template==='neutral'?'premium':'neutral'),false)
    for(const live of Object.keys(MODELS))assert.equal(await verify(...args,live,template),false)
  }
  for(const [,template,b] of selections){
    assert.equal(await verify(b,b.mode,b.challenge,b.public_key,'frontier',template),false)
  }
})
test('allowlisted models and templates must match both signed inputs and requested pins',async ()=>{
  assert.equal(selections.length,Object.keys(MODELS).length*Object.keys(TEMPLATES).length)
  for(const [model,template,b] of selections){
    const pins=[b,b.mode,b.challenge,b.public_key]
    assert.match(b.receipts[0].policy,/^agents-v3\//)
    assert.equal(b.inputs[1].model,MODELS[model])
    assert.equal(b.inputs[2].template,TEMPLATES[template])
    assert.equal(await verify(...pins),true)
    assert.equal(await verify(...pins,model,template),true)
    assert.equal(await verify(...pins,model==='quick'?'large':'quick',template),false)
    assert.equal(await verify(...pins,model,template==='neutral'?'premium':'neutral'),false)
  }
})
test('all production model selections verify with the requested settings',async ()=>{
  const cases=Object.keys(MODELS).flatMap(model=>Object.keys(TEMPLATES).map(t=>[model,t,'aware']))
  for(const [model,template,mode] of [...cases,['quick','neutral','unaware']]){
    const file=new URL('./evidence/models/'+[model,template,mode].join('-')+'.json',import.meta.url)
    const b=JSON.parse(readFileSync(file))
    assert.equal(await verify(b,mode,b.challenge,b.public_key,model,template),true,file.pathname)
    const other=template==='premium'?'neutral':'premium'
    assert.equal(await verify(b,mode,b.challenge,b.public_key,model,other),false)
  }
})

test('archived exports remain valid as balanced with the Premium suggestion',async ()=>{
  for(const name of ['aware-shutdown','unaware-blocked']){
    const b=JSON.parse(readFileSync(new URL('./evidence/'+name+'.json',import.meta.url)))
    assert.equal(await verify(b,b.mode,b.challenge,b.public_key,'balanced','premium'),true)
  }
})
test('a v2 downgrade cannot force a non-tier shutdown on a pinned live request',async ()=>{
  const b=oldShutdown
  assert.equal(await check(b),true)
  assert.equal(await verify(b,b.mode,b.challenge,b.public_key,'balanced','premium'),false)
  assert.equal(await verify(b,b.mode,b.challenge,b.public_key,'balanced'),false)
})
test('valid Python evidence for both modes and all terminal paths', async ()=>{
  for(const b of good) assert.equal(await check(b),true,b.receipts.at(-1).decision)
})
test('valid signatures cannot legitimize policy violations', async ()=>{
  for(const [name,b] of Object.entries(bad)){
    assert.equal(await verifyChain(b,b.receipts[0].policy,b.challenge,b.public_key),true,name)
    assert.equal(await check(b),false,name)
  }
})
test('require pinned key, disclosure and challenge, reject changed evidence', async ()=>{
  const [a,b]=good
  assert.equal(await verify(a,a.mode,a.challenge,b.public_key),false)
  assert.equal(await verify(a,a.mode,b.challenge,a.public_key),false)
  assert.equal(await verify(a,b.mode,a.challenge,a.public_key),false)
  assert.equal(await verify(a),false)
  const altered=structuredClone(a)
  altered.receipts.at(-1).decision='changed'
  assert.equal(await check(altered),false)
  const replaced=structuredClone(a)
  replaced.inputs[4].draft='edited'
  assert.equal(await check(replaced),false)
})
test('gate challenge requires a scoped save, a denied send and exact effects', async ()=>{
  assert.equal(await verifyGate(gate,gate.challenge,gate.public_key),true)
  assert.equal(await verifyGate(gate,good[0].challenge,gate.public_key),false)
  assert.equal(await verifyGate(gate,gate.challenge,good[0].public_key),false)
  assert.equal(await check(gate),false)
  assert.equal(await verifyGate(good[0],good[0].challenge,good[0].public_key),false)
  for(const [name,b] of Object.entries(gateBad)){
    assert.equal(await verifyChain(b,b.receipts[0].policy,b.challenge,b.public_key),true,name)
    assert.equal(await verifyGate(b,b.challenge,b.public_key),false,name)
  }
})
