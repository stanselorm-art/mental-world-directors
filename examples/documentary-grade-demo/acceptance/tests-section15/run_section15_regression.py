#!/usr/bin/env python3
"""Run complete required regression suites with exact IDs and immutable source hashes."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest

REPO = Path('/workspace/scratch/96206dc4d584/mental-world-directors')
OUT = Path('/workspace/scratch/96206dc4d584/acceptance/tests-section15')
VALIDATOR = Path('/home/agent/.codex/skills/oai/skill-creator/scripts/quick_validate.py')


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


class RecordedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []
        self.active = None

    def startTest(self, test):
        self.active = {'id': test.id(), 'status': 'running'}
        self.started = time.monotonic()
        super().startTest(test)

    def stopTest(self, test):
        self.active['seconds'] = round(time.monotonic() - self.started, 6)
        self.records.append(self.active)
        super().stopTest(test)

    def addSuccess(self, test):
        self.active['status'] = 'passed'
        super().addSuccess(test)

    def addFailure(self, test, err):
        self.active['status'] = 'failed'
        super().addFailure(test, err)

    def addError(self, test, err):
        if self.active is not None:
            self.active['status'] = 'error'
        super().addError(test, err)

    def addSkip(self, test, reason):
        if self.active is not None:
            self.active.update(status='skipped', reason=reason)
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, err):
        self.active['status'] = 'expected_failure'
        super().addExpectedFailure(test, err)

    def addUnexpectedSuccess(self, test):
        self.active['status'] = 'unexpected_success'
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.active['status'] = 'failed_subtest'
            self.active.setdefault('failed_subtests', []).append(subtest.id())
        super().addSubTest(test, subtest, err)


def worker(name):
    configurations = {
        'motion-unittest': ('skills/direct-mental-world-motion/tests', 'test*.py'),
        'flyer-unittest': ('skills/design-mental-world-flyers/tests', 'test*.py'),
        'offline-harness': ('tools', 'test_offline_acceptance.py'),
    }
    directory, pattern = configurations[name]
    suite = unittest.TestLoader().discover(str(REPO / directory), pattern=pattern)
    ids = [test.id() for test in flatten(suite)]
    write(OUT / (name + '-selection.json'), {'discovered': len(ids), 'selected': ids, 'excluded': []})
    started = time.monotonic()
    result = unittest.TextTestRunner(verbosity=2, resultclass=RecordedResult).run(suite)
    report = {
        'name': name, 'tests_run': result.testsRun,
        'passed': sum(r['status'] == 'passed' for r in result.records),
        'skipped': [{'id': t.id(), 'reason': reason} for t, reason in result.skipped],
        'failures': [{'id': t.id(), 'traceback': trace} for t, trace in result.failures],
        'errors': [{'id': t.id(), 'traceback': trace} for t, trace in result.errors],
        'expected_failures': [{'id': t.id(), 'traceback': trace} for t, trace in result.expectedFailures],
        'unexpected_successes': [t.id() for t in result.unexpectedSuccesses],
        'success': result.wasSuccessful(), 'seconds': round(time.monotonic() - started, 3),
        'excluded_modules': [], 'test_results': result.records,
    }
    write(OUT / (name + '-results.json'), report)
    return 0 if result.wasSuccessful() else 1


def source_snapshot():
    paths = subprocess.check_output(['git', 'ls-files', '-z', '--', 'skills', 'examples/documentary-grade-demo', 'tools'], cwd=REPO).decode().split('\0')
    records = [{'path': path, 'sha256': sha(REPO / path), 'bytes': (REPO / path).stat().st_size}
               for path in sorted(paths) if path and not path.startswith('examples/documentary-grade-demo/acceptance/')]
    payload = json.dumps(records, sort_keys=True, separators=(',', ':')).encode()
    return {
        'schema': 'mental-world-regression-source-snapshot/1', 'captured_utc': now(),
        'git_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
        'python': sys.version, 'source_records': records, 'source_digest': hashlib.sha256(payload).hexdigest(),
        'scope': 'Every tracked skill, demo and tool file, including tests, references and bundled assets. Acceptance artifacts and root README/CHANGELOG are excluded; they may be packaged concurrently and are not executed test inputs.',
        'external_metadata_validator': {'path': str(VALIDATOR), 'sha256': sha(VALIDATOR)},
        'runner': {'path': str(Path(__file__).resolve()), 'sha256': sha(Path(__file__).resolve())},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', choices=['motion-unittest', 'flyer-unittest', 'offline-harness'])
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker)
    OUT.mkdir(exist_ok=False)
    initial = source_snapshot()
    write(OUT / 'source-snapshot.json', initial)
    python = sys.executable
    specs = [
        {'name': name, 'kind': 'unittest', 'timeout': 900,
         'command': [python, '-B', str(Path(__file__).resolve()), '--worker', name]}
        for name in ('motion-unittest', 'flyer-unittest', 'offline-harness')
    ]
    for prefix in ('motion', 'flyer'):
        skill = 'direct-mental-world-motion' if prefix == 'motion' else 'design-mental-world-flyers'
        specs.append({'name': prefix + '-brand-engine', 'kind': 'brand', 'timeout': 60,
                      'command': ['node', 'skills/' + skill + '/scripts/brand_engine_test.cjs']})
    for name in ('timing', 'choreography'):
        specs.append({'name': name, 'kind': 'json_checks', 'timeout': 120,
                      'command': [python, '-B', 'skills/direct-mental-world-motion/scripts/' + name + '_test.py']})
    for prefix in ('motion', 'flyer'):
        skill = 'direct-mental-world-motion' if prefix == 'motion' else 'design-mental-world-flyers'
        specs.append({'name': prefix + '-skill-metadata', 'kind': 'metadata', 'timeout': 30,
                      'command': [python, '-B', str(VALIDATOR), 'skills/' + skill]})
    write(OUT / 'commands.json', {'cwd': str(REPO), 'environment_overrides': {'PYTHONDONTWRITEBYTECODE': '1'}, 'suites': specs})
    started = now()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')

    def run(spec):
        begin = time.monotonic()
        log = OUT / (spec['name'] + '.log')
        print(json.dumps({'started_suite': spec['name'], 'utc': now()}), flush=True)
        timed_out = False
        with log.open('w', encoding='utf-8') as stream:
            try:
                completed = subprocess.run(spec['command'], cwd=REPO, env=env, stdout=stream,
                                           stderr=subprocess.STDOUT, timeout=spec['timeout'], check=False)
                exit_code = completed.returncode
            except subprocess.TimeoutExpired:
                timed_out, exit_code = True, None
                stream.write('\nRunner timeout exceeded.\n')
        item = dict(spec, exit_code=exit_code, timeout_exceeded=timed_out,
                    seconds=round(time.monotonic() - begin, 3), log=log.name, log_sha256=sha(log))
        item['success'] = exit_code == 0
        if spec['kind'] == 'unittest':
            path = OUT / (spec['name'] + '-results.json')
            if path.is_file():
                item['result'] = read_result = json.loads(path.read_text())
                item['success'] &= read_result['success']
        elif spec['kind'] == 'brand':
            labels = re.findall(r'^PASS (.+)$', log.read_text(), re.MULTILINE)
            declared = re.findall(r'^Completed (\d+) checks\.$', log.read_text(), re.MULTILINE)
            item['check_results'] = [{'id': label, 'status': 'passed'} for label in labels]
            item['checks_run'] = item['checks_passed'] = len(labels)
            item['success'] &= len(declared) == 1 and int(declared[0]) == len(labels)
        elif spec['kind'] == 'json_checks' and exit_code == 0:
            data = json.loads(log.read_text())
            item.update(check_results=data['results'], checks_run=data['total'], checks_passed=data['passed'])
            item['success'] &= data['total'] == data['passed']
        elif spec['kind'] == 'metadata':
            item['message'] = log.read_text().strip()
        print(json.dumps({'completed_suite': spec['name'], 'success': item['success'],
                          'seconds': item['seconds'], 'tests_or_checks': item.get('checks_run', item.get('result', {}).get('tests_run', 1))}), flush=True)
        return item

    results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(run, spec) for spec in specs]
        for future in as_completed(futures):
            results.append(future.result())
            write(OUT / 'progress.json', {'started_utc': started, 'completed_suites': results})
    ordering = {spec['name']: i for i, spec in enumerate(specs)}
    results.sort(key=lambda item: ordering[item['name']])
    after = source_snapshot()
    before_map = {r['path']: r['sha256'] for r in initial['source_records']}
    after_map = {r['path']: r['sha256'] for r in after['source_records']}
    changed = [name for name in sorted(set(before_map) | set(after_map)) if before_map.get(name) != after_map.get(name)]
    verification = {'source_digest_before': initial['source_digest'], 'source_digest_after': after['source_digest'],
                    'changed_files': changed, 'unchanged': not changed,
                    'external_validator_unchanged': after['external_metadata_validator'] == initial['external_metadata_validator'],
                    'runner_unchanged': after['runner'] == initial['runner']}
    write(OUT / 'source-verification.json', verification)
    units = [r['result'] for r in results if r['kind'] == 'unittest' and 'result' in r]
    passed_units = sum(r['passed'] for r in units)
    passed_checks = sum(r.get('checks_passed', 0) for r in results)
    summary = {'unittest_tests_passed': passed_units, 'script_checks_passed': passed_checks,
               'total_tests_and_checks_passed': passed_units + passed_checks,
               'metadata_checks_passed': sum(r['success'] for r in results if r['kind'] == 'metadata'),
               'skipped': sum(len(r['skipped']) for r in units),
               'failed_suites': [r['name'] for r in results if not r['success']],
               'source_bytes_unchanged': verification['unchanged'],
               'all_suites_successful': all(r['success'] for r in results)}
    write(OUT / 'results.json', {'schema': 'mental-world-section15-regression/1', 'started_utc': started,
                               'completed_utc': now(), 'suites': results, 'summary': summary})
    lines = ['# Section 15 complete regression validation', '',
             f"{summary['total_tests_and_checks_passed']} tests/checks passed, plus {summary['metadata_checks_passed']} skill metadata checks. Skipped: {summary['skipped']}.", '',
             '| Suite | Passed | Evidence |', '| --- | ---: | --- |']
    for item in results:
        number = item.get('checks_passed', item.get('result', {}).get('passed', int(item['success'])))
        lines.append(f"| {item['name']} | {number} | [{item['log']}]({item['log']}) |")
    lines += ['', 'All motion unittest tests, including test_demo_pipeline, were discovered and executed in this run; no module or test was excluded. Exact unittest IDs and outcomes are preserved in the selection/results JSON files. Standalone script check labels and metadata commands/results are recorded in results.json and commands.json.', '',
              f"The source snapshot covers {len(initial['source_records'])} tracked skill, demo and tool files, including references, tests and bundled assets. Aggregate source SHA-256: `{initial['source_digest']}`. The immutable-source check is recorded in source-verification.json.", '',
              'Root README/CHANGELOG and acceptance artifacts are outside this immutable execution-input set, allowing separate narrative/evidence packaging. No executed source or reference is excluded from the snapshot.', '',
              'These are code/data regression results. They do not establish continuous film playback quality, listening quality or an artistic pass.', '']
    (OUT / 'SUMMARY.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'finished': True, 'summary': summary, 'source_verification': verification}), flush=True)
    return 0 if summary['all_suites_successful'] and verification['unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
