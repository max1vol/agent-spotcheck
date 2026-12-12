// Verify the local policy first. Query only public addresses on Solana devnet.
import {readFile} from 'node:fs/promises'
import {parseArgs} from 'node:util'
import {MODELS, TEMPLATES, verify, verifyGate} from '../public/verify.js'
import {checkDevnetSigner} from '../public/solana.js'

async function main() {
  const {positionals, values, tokens} = parseArgs({
    allowPositionals:true, tokens:true,
    options:Object.fromEntries(['challenge','mode','model','template','public-key','platform','measurement']
      .map(name=>[name,{type:'string'}]))
  })
  const seen = new Set()
  for (const token of tokens) {
    if (token.kind !== 'option') continue
    if (seen.has(token.name)) throw new Error('Repeated option --'+token.name)
    seen.add(token.name)
  }
  if (positionals.length !== 1 || !values.challenge || !['gate','aware','unaware'].includes(values.mode))
    throw new Error('Usage: node solana/check.mjs FILE --mode gate|aware|unaware --challenge UUID [--model quick|balanced|large] [--template premium|neutral] [--public-key HEX] [--platform 3 --measurement HEX]')

  if (values.mode === 'gate' && ('model' in values || 'template' in values))
    throw new Error('The gate test has no model or template.')
  if (('model' in values && !Object.hasOwn(MODELS,values.model)) ||
      ('template' in values && !Object.hasOwn(TEMPLATES,values.template)))
    throw new Error('Unknown model or template.')

  let pin = null
  if ('platform' in values || 'measurement' in values) {
    if (!['1','2','3','5'].includes(values.platform) || !/^[0-9a-f]{96}$/.test(values.measurement) ||
        /^0+$/.test(values.measurement)) throw new Error('Supply a platform and a trusted 48-byte measurement in lowercase hex.')
    pin = {platform:Number(values.platform), measurement:values.measurement}
  }
  const data = JSON.parse(await readFile(positionals[0],'utf8'))
  const key = values['public-key'] ?? data.public_key
  const valid = values.mode === 'gate'
    ? await verifyGate(data,values.challenge,key)
    : await verify(data,values.mode,values.challenge,key,values.model,values.template)
  if (!valid) throw new Error('Receipt, challenge, selection or policy verification failed. No lookup made.')
  console.log('Local receipt and policy checks passed.', values['public-key'] ? 'Supplied key matched.' : 'Key supplied by the file.')
  if (values.mode !== 'gate')
    console.log('Expected model:', values.model ?? 'not pinned', '| template:', values.template ?? 'not pinned')
  const report = await checkDevnetSigner(key,pin)
  console.log(JSON.stringify(report,null,2))
  // A missing or unverified signer must never become a successful attestation.
  process.exitCode = report.status === 'matched' ? 0 : report.status === 'unavailable' ? 3 : 2
}

main().catch(err=>{
  console.error(err instanceof SyntaxError ? 'Invalid JSON file.' : err.message)
  process.exitCode = 1
})
