import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

DEPLOY = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('actions', DEPLOY / 'actions.py')
actions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(actions)

CURRENT = {'id': 2, 'workflow_id': 7, 'created_at': '2026-12-11T00:15:30Z'}


def first(conclusion, status='completed', created='2026-12-10T23:16:02Z', run_id=1):
    return {'id': run_id, 'status': status, 'conclusion': conclusion, 'created_at': created}


class NightlyGateTest(unittest.TestCase):
    def test_retry_is_skipped_only_after_a_successful_first_run(self):
        self.assertFalse(actions.nightly_retry_needed(CURRENT, [CURRENT, first('success')]))
        for conclusion in ('failure', 'cancelled', 'timed_out', 'startup_failure', None):
            self.assertTrue(actions.nightly_retry_needed(CURRENT, [first(conclusion)]), conclusion)
        self.assertTrue(actions.nightly_retry_needed(CURRENT, [first(None, status='in_progress')]))

    def test_missing_or_older_first_run_triggers_the_retry(self):
        self.assertTrue(actions.nightly_retry_needed(CURRENT, [CURRENT]))
        self.assertTrue(actions.nightly_retry_needed(CURRENT, [first('success', created='2026-12-09T23:15:00Z')]))

    def test_latest_previous_run_decides(self):
        runs = [first('success', created='2026-12-10T22:00:00Z', run_id=0), first('failure')]
        self.assertTrue(actions.nightly_retry_needed(CURRENT, runs))

    def gate(self, schedule, api=None):
        with tempfile.NamedTemporaryFile('r') as output:
            env = {'GITHUB_EVENT_NAME': 'schedule', 'UID_SCHEDULE': schedule, 'GITHUB_OUTPUT': output.name,
                   'GITHUB_REPOSITORY': 'owner/repo', 'GITHUB_RUN_ID': '2', 'GITHUB_TOKEN': 't'}
            with patch.dict(os.environ, env, clear=True), patch.object(actions, 'github_api', api):
                actions.nightly_gate()
            return output.read()

    def test_gate_reads_the_api_only_for_the_retry_cron_and_fails_open(self):
        self.assertEqual(self.gate('15 23 * * *'), 'run=true\n')
        responses = {'/repos/owner/repo/actions/runs/2': CURRENT,
                     '/repos/owner/repo/actions/workflows/7/runs?event=schedule&branch=main&per_page=20':
                         {'workflow_runs': [CURRENT, first('success')]}}
        self.assertEqual(self.gate('15 0 * * *', responses.__getitem__), 'run=false\n')

        def broken(path):
            raise urllib.error.URLError('offline')
        self.assertEqual(self.gate('15 0 * * *', broken), 'run=true\n')


if __name__ == '__main__':
    unittest.main()
