// Compares what an SDK did (seen.json, written by its run file) with expect.json.   node compare.mjs python/
// Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { isDeepStrictEqual } from 'node:util'

const read = (name) => JSON.parse(readFileSync(join(process.argv[2], name)))
const seen = read('seen.json')
const expected = read('expect.json')
console.log(`=== results, ${seen.sdk}, ${seen.runtime}\n${JSON.stringify(seen.cases, null, 2)}\n`)
let wrong = 0
for (const title of new Set([...Object.keys(expected), ...Object.keys(seen.cases)])) {
  const ok = isDeepStrictEqual(seen.cases[title], expected[title])
  if (!ok) wrong += 1
  console.log(`${ok ? 'as expected' : 'DIFFERENT  '}  ${title}`)
  if (!ok) console.log(`  expected ${JSON.stringify(expected[title])}\n  seen     ${JSON.stringify(seen.cases[title])}`)
}
console.log(`\n${seen.sdk}: ${Object.keys(seen.cases).length} cases, ${wrong} different from expect.json`)
process.exit(wrong ? 1 : 0)
