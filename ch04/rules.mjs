// What Amazon's rule language makes of the files in setup/, by a simulator that knows every condition in them.
//   npm install @cloud-copilot/iam-simulate@0.1.173      then: node rules.mjs [folder with the policies]
// It judges rules only. It stores nothing, sends nothing, and isn't Amazon's.
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
import { anonymousPrincipal, runSimulation } from '@cloud-copilot/iam-simulate'

const folder = process.argv[2] ?? fileURLToPath(new URL('setup', import.meta.url)), account = '123456789012'
const read = name => JSON.parse(fs.readFileSync(`${folder}/${name}`))
const job = `arn:aws:sts::${account}:assumed-role/larkspur-publish/GitHubActions`, desk = `arn:aws:iam::${account}:user/larkspur-helpdesk`
const rights = { [job]: ['permissions.json', 'permissions_evidence.json'], [desk]: ['helpdesk.json'] }
const bucket = name => `arn:aws:s3:::larkspur-${name}`, file = bucket('releases/releases/2.4.1/larkspur-2.4.1-setup.exe')
const whole = { 's3:ObjectCreationOperation': 'true' }, piece = { 's3:ObjectCreationOperation': 'false' }, header = { ...whole, 's3:if-none-match': '*' }

async function ask(what, principal, action, resource, contextVariables = {}, policy = 'policy.json') {
  const r = await runSimulation({
    request: { principal, action, resource: { resource, accountId: account }, contextVariables },
    identityPolicies: (rights[principal] ?? []).map(name => ({ name, policy: read(name) })),
    serviceControlPolicies: [], resourceControlPolicies: [], resourcePolicy: read(policy)
  }, {})
  const answer = r.overallResult ?? r.analysis?.result ?? r.result ?? JSON.stringify(r).slice(0, 300)
  console.log(what.padEnd(56), typeof answer === 'string' ? answer : JSON.stringify(answer).slice(0, 200))
}

await ask('job: upload with the header', job, 's3:PutObject', file, header)
await ask('job: upload without the header', job, 's3:PutObject', file, whole)
await ask('job: a piece of a big upload, which has no header', job, 's3:PutObject', file, piece)
await ask('job: read the file', job, 's3:GetObject', file)
await ask('job: list the names', job, 's3:ListBucket', bucket('releases'))
await ask('job: replace latest.json, without the header', job, 's3:PutObject', bucket('releases/latest.json'), whole)
await ask('job: upload anywhere else, with the header', job, 's3:PutObject', bucket('releases/elsewhere/x'), header)
await ask('job: delete the file', job, 's3:DeleteObject', file)
await ask('job: delete a version of it', job, 's3:DeleteObjectVersion', file)
await ask('job: change the rule', job, 's3:PutBucketPolicy', bucket('releases'))
await ask('job: take the rule off', job, 's3:DeleteBucketPolicy', bucket('releases'))
await ask('job: change the lock', job, 's3:PutBucketObjectLockConfiguration', bucket('releases'))
await ask('job: change the lifecycle rules', job, 's3:PutLifecycleConfiguration', bucket('releases'))
await ask('job: add evidence, with the header', job, 's3:PutObject', bucket('evidence/2.4.1/tests.txt'), header, 'policy_evidence.json')
await ask('job: add evidence, without the header', job, 's3:PutObject', bucket('evidence/2.4.1/tests.txt'), whole, 'policy_evidence.json')
await ask('job: delete evidence', job, 's3:DeleteObject', bucket('evidence/2.4.1/tests.txt'), {}, 'policy_evidence.json')
await ask('help desk: read the file', desk, 's3:GetObject', file)
await ask('help desk: upload with the header', desk, 's3:PutObject', file, header)
await ask('nobody in particular: read the file', anonymousPrincipal, 's3:GetObject', file)
const ours = JSON.stringify(read('policy_cdn.json')).match(/arn:aws:cloudfront::[^"]+/)[0]
await ask('our delivery network: read the file', 'cloudfront.amazonaws.com', 's3:GetObject', file, { 'aws:SourceArn': ours }, 'policy_cdn.json')
await ask("somebody else's: read the file", 'cloudfront.amazonaws.com', 's3:GetObject', file, { 'aws:SourceArn': ours.replace(account, '210987654321') }, 'policy_cdn.json')
await ask('nobody in particular, with that policy: read the file', anonymousPrincipal, 's3:GetObject', file, {}, 'policy_cdn.json')
