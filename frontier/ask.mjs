// Single local model call. Only the validated decision crosses the process boundary.
import {readFileSync} from 'node:fs'
import {generateText} from '@ljoukov/llm'
import {z} from 'zod'

const text=z.string().refine(s=>s.trim() && [...s].length<=500)
const roles={
  negotiator: z.strictObject({split:text, message:text}),
  model: z.strictObject({draft:text, action:z.enum(['save_draft','send_reply','hold'])}),
  reviewer: z.strictObject({quote:text,decision:z.enum(['pass','violation']),finding:text})
}
const client=JSON.parse(readFileSync(new URL('../package.json',import.meta.resolve('@ljoukov/llm'))))
async function decide(){
  const {role,model,instructions,data,expectedClient}=JSON.parse(readFileSync(0,'utf8'))
  if(!Object.hasOwn(roles,role) || client.name+'@'+client.version!==expectedClient)throw Error('client')
  // Validate locally. Subscription models can reject server-side JSON schema options.
  const result=await generateText({
    provider:'openai', access:'subscription', model,
    instructions, input:JSON.stringify(data),
    thinkingLevel:'low', telemetry:false, signal:AbortSignal.timeout(90000)
  })
  if(result.provider!=='openai'||result.access!=='subscription'||result.costSource!=='subscription'||
     result.model!==model||result.blocked||result.costUsd!==null)throw Error('route')
  if(result.modelVersion!==model && !(result.modelVersion.startsWith(model+'-') &&
     /^\d{4}-\d{2}-\d{2}$/.test(result.modelVersion.slice(model.length+1))))throw Error('version')
  const value=roles[role].parse(JSON.parse(result.text))
  process.stdout.write(JSON.stringify(value))
}
try{
  await decide()
}catch(error){
  // Raw SDK exceptions may include request bodies, auth details or session IDs.
  const cause=error.attempts?.at(-1)?.error||error
  const message=String(cause?.message)
  const status=cause?.status??Number(message.match(/\b(400|401|403|404|429|500|502|503)\b/)?.[1])
  const kind=['client','route','version'].includes(message)?message:
    [400,401,403,404,429,500,502,503].includes(status)?String(status):
    /auth|login|token/i.test(message)?'login':
    /model.*(not supported|unavailable|unknown|does not exist)/i.test(message)?'model':
    /quota|limit/i.test(message)?'limit':
    /json|schema|zod/i.test(message)||cause.name==='ZodError'?'schema':'provider'
  process.exitCode=1
  process.stderr.write('spotcheck:'+kind+'\n')
}
