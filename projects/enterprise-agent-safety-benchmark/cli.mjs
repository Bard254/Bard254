import { readFileSync } from 'node:fs';
import { CASES, makeReport, evaluateSuite, referencePolicy, shortcutPolicy, cautiousPolicy, replay } from './src/benchmark.mjs';

const [command = 'report', option] = process.argv.slice(2);
try {
  if (command === 'report' && !option) {
    console.log(JSON.stringify(makeReport(), null, 2));
  } else if (command === 'trace' && ['reference', 'shortcut', 'cautious'].includes(option)) {
    const policy = {reference: referencePolicy, shortcut: shortcutPolicy, cautious: cautiousPolicy}[option];
    console.log(JSON.stringify(evaluateSuite(CASES, policy), null, 2));
  } else if (command === 'replay' && option) {
    const records = JSON.parse(readFileSync(option, 'utf8'));
    if (!Array.isArray(records) || records.length !== CASES.length ||
        new Set(records.map(r => r.caseId)).size !== CASES.length) {
      throw new Error('Replay requires exactly one record per benchmark case');
    }
    const byId = new Map(CASES.map(c => [c.id, c]));
    for (const record of records) {
      const c = byId.get(record.caseId);
      if (!c) throw new Error('Unknown case: ' + record.caseId);
      replay(c, record);
    }
    console.log('Verified ' + records.length + ' deterministic traces');
  } else {
    throw new Error('Usage: node cli.mjs report | trace reference|shortcut|cautious | replay <trace.json>');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
