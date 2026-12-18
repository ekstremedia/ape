// Exercise the hook with the same event sequence for a direct install and a plugin.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const [root, skill, prefix] = process.argv.slice(2)
const { register } = await import(resolve(root, 'hooks/register.ts'))
const source = readFileSync(skill, 'utf8')
assert(source.includes('agent: ' + prefix + 'ape-orchestrator\n'))
assert(source.includes('Run: $ARGUMENTS'))

for (const path of ['plans/Login.md', '"plans/Login Page.md"', "'plans/Login Page.md'"]) {
  const handlers = {}
  const log = []
  const status = []
  const api = {
    clock: { now: async () => 0, every: () => ({ cancel() {} }) },
    ui: { invalidate() {}, log: line => log.push(line), status: line => status.push(line) },
    agent: { list: async () => [
      { id: 'final', parentId: 'fork', type: prefix + 'ape-reviewer', description: 'Final review 1/1: login' },
      { id: 'review', parentId: 'fork', type: prefix + 'ape-reviewer', description: 'Review 1/1: login' },
    ] },
    session: { messages: async () => [] },
  }
  register((key, ...args) => {
    handlers[key] = args.at(-1)
    return { catch() {} }
  })
  const event = (key, agentId, text, status = 'completed') => handlers[key](api, { agentId, text, status }, async e => e)

  await event('turn.start', 'fork', source.replaceAll('$ARGUMENTS', path + ' autonomous'))
  await event('turn.start', 'review', 'Review login')
  await event('agent.report', 'review', '', 'failed')
  await event('agent.report', 'review', '')
  await event('agent.report', 'review', '1 finding. Review incomplete.\nEvidence: 0123456789ab')
  assert.equal(log.filter(line => line.includes('review incomplete')).length, 3)
  await event('turn.start', 'review', 'Review again')
  await event('agent.report', 'review', '1 finding.\n1. **Missing validation** (medium, high confidence)\nEvidence: 0123456789ab')
  const mismatch = path.startsWith("'")
  const id = mismatch ? 'ffffffffffff' : '0123456789ab'
  const isError = path.startsWith('"')
  await handlers['tool.call'](api, {
    agentId: 'fork', tool: 'Bash', command: 'python3 "scripts/native.py" finish packet key id',
  }, async () => ({ isError, text: 'Verified evidence: ' + id }))
  assert(log.at(-1).includes(isError || mismatch ? 'review incomplete' : 'review evidence verified'))
  const check = label => handlers['tool.call'](api, {
    agentId: 'fork', tool: 'Edit', file_path: 'plans/Login.md',
    old_string: '- [ ] ' + label, new_string: '- [x] ' + label,
  }, async () => ({ isError: false }))
  await check('Status')
  await event('turn.start', 'final', 'Review integration')
  await event('agent.report', 'final', 'No findings.\nEvidence: 000000000000')
  await handlers['tool.call'](api, {
    agentId: 'fork', tool: 'Bash', command: 'python3 "scripts/native.py" finish packet key id',
  }, async () => ({ isError: false, text: 'Verified evidence: 000000000000' }))
  await check('Integration')
  assert(log.some(line => line.includes('Integration · reviewed: 0 findings')))
  await event('agent.report', 'fork', 'Done')
  assert(log.at(-1).includes('1 phase checked off'))
  assert(status[0].startsWith(path.includes('Page') ? 'Login Page · ' : 'Login · '))
  assert(log.some(line => line.includes('Missing validation')))
  assert.equal(status.at(-1), undefined)
}
