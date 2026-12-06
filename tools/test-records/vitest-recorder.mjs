// Vitest reporter: stack every local `npm test` run of the member app (frontend/) or the staff app (staff/)
// into Docs/Testing (see testrecords.py, which does the writing). Skipped on CI and when ABHIJATRI_TEST_RECORD=0.
// It never changes a test result: if Python is missing or recording fails, it prints one line and returns.

import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const CORE = join(dirname(fileURLToPath(import.meta.url)), 'testrecords.py');
const PYTHONS = [['python3'], ['python'], ['py', '-3']];

function enabled() {
  const ci = (process.env.CI ?? '').trim().toLowerCase();
  if (!['', '0', 'false', 'no'].includes(ci)) return false;
  return !['0', 'false', 'no', 'off'].includes((process.env.ABHIJATRI_TEST_RECORD ?? '1').trim().toLowerCase());
}

// `vitest run` with no file filter and no -t pattern is a full run.
function filtered(argv) {
  const args = argv.slice(2);
  const at = args.indexOf('run');
  const rest = at >= 0 ? args.slice(at + 1) : args;
  const valueFlags = new Set(['-t', '--testNamePattern', '--reporter', '--project', '--dir', '--root', '-r', '--config', '-c', '--shard']);
  for (let i = 0; i < rest.length; i += 1) {
    const arg = rest[i];
    if (arg === '-t' || arg === '--testNamePattern' || arg.startsWith('--testNamePattern=') || arg.startsWith('--shard')) return true;
    if (valueFlags.has(arg)) { i += 1; continue; }
    if (!arg.startsWith('-')) return true;
  }
  return false;
}

export default class AbhijatriRecorder {
  constructor() {
    this.started = Date.now();
    this.vitest = undefined;
  }

  onInit(vitest) {
    this.vitest = vitest;
    this.started = Date.now();
  }

  onTestRunEnd(testModules, unhandledErrors, reason) {
    if (!enabled() || this.vitest?.config?.watch) return;
    const root = this.vitest?.config?.root ?? process.cwd();
    const suite = basename(root) === 'staff' ? 'staff' : 'frontend';
    const cases = [];
    const errors = [];
    for (const module of testModules) {
      const file = relative(root, module.moduleId).split(sep).join('/');
      for (const error of module.errors()) errors.push(`${file}: ${error.message ?? error}`);
      for (const test of module.children.allTests()) {
        const result = test.result();
        const outcome = result.state === 'passed' ? 'passed' : result.state === 'failed' ? 'failed' : 'skipped';
        const message = result.errors?.[0]?.message ?? null;
        cases.push({ file, name: test.fullName, param: null, title: test.fullName, kind: 'unit', outcome, message });
      }
    }
    for (const error of unhandledErrors ?? []) errors.push(`unhandled: ${error.message ?? error}`);
    if (!cases.length && !errors.length) return;
    const raw = {
      suite,
      full: !filtered(process.argv) && !this.vitest?.config?.testNamePattern,
      interrupted: reason === 'interrupted',
      scope: ['vitest', ...process.argv.slice(2).filter((a) => !a.startsWith('--reporter'))].join(' '),
      duration: (Date.now() - this.started) / 1000,
      files: {},
      errors,
      cases,
    };
    const folder = mkdtempSync(join(tmpdir(), 'abhijatri-test-records-'));
    const file = join(folder, 'raw.json');
    try {
      writeFileSync(file, JSON.stringify(raw), 'utf8');
      for (const [command, ...prefix] of PYTHONS) {
        const done = spawnSync(command, [...prefix, CORE, 'ingest', file], { encoding: 'utf8' });
        if (done.error || done.status === 9009) continue; // not installed, or the Windows Store placeholder
        const line = (done.status === 0 ? done.stdout : done.stderr).trim().split(/\r?\n/).pop();
        console.log(done.status === 0 ? line : `test records: not saved (${line})`);
        return;
      }
      console.log('test records: not saved (no Python 3 on PATH; install it or run tests from a shell that has it)');
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  }
}
