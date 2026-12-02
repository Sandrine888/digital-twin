"""真实 A 数据的关键约束与随机回放回归：python -m unittest -v。"""
from copy import deepcopy
import json
import unittest

from scheduler import ASSETS, Scheduler


class SchedulerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = Scheduler()
        cls.default = cls.engine.run(20261118)

    def test_replay_matches_a_uploaded_round(self):
        original = json.loads((ASSETS / 'round.json').read_text(encoding='utf-8'))
        self.assertEqual(self.default['round']['drawn_events'], original['drawn_events'])
        self.assertEqual(Scheduler().run(20261118), self.default)
        self.assertNotEqual(self.engine.draw(20261118), self.engine.draw(20261119))

    def test_multi_resource_baseline_and_real_durations(self):
        baseline = {p['id']: p for p in self.engine.baseline}
        self.assertEqual(self.engine.step, 5)
        self.assertEqual(baseline['J3']['end'] - baseline['J3']['start'], 25)
        self.assertEqual(baseline['J6']['end'] - baseline['J6']['start'], 15)
        self.assertEqual(baseline['J5']['teams'], ['T1', 'T3'])
        self.assertEqual(baseline['J5']['tools'], ['E1', 'E2'])
        self.assertEqual(self.engine.validate(self.engine.baseline, self.engine.tasks), [])

    def test_events_are_independent_and_denominator_is_dynamic(self):
        for event in self.default['events']:
            self.assertEqual(self.engine.compare(event['event']), event)
            total = 7 if event['event']['type'] == 'insert_task' else 6
            for row in event['strategies']:
                self.assertEqual(row['metrics']['total'], total)
                self.assertEqual(len(row['plan']), total)
                self.assertEqual(row['raw_score'], round(sum(b['weighted'] for b in row['score_breakdown']), 1))
                self.assertEqual(row['metrics']['recovery'] % 10, 0)

    def test_fault_interrupts_only_remaining_work_and_keeps_all_resources(self):
        fault = next(e for e in self.default['events'] if e['event']['type'] == 'tool_failure')
        self.assertIsNone(fault['recommended'])
        for row in fault['strategies']:
            if row['name'] == '坚持原计划':
                self.assertFalse(row['compliant'])
                self.assertEqual(row['score'], 0)
                self.assertIsNone(row['rank'])
                continue
            self.assertTrue(row['compliant'], row['violations'])
            j5 = next(p for p in row['plan'] if p['id'] == 'J5')
            self.assertEqual(j5['start'], 65)
            self.assertEqual(j5['end'], 125)
            self.assertEqual(j5['segments'], [{'start': 65, 'end': 70}, {'start': 100, 'end': 125}])
            self.assertEqual(j5['pauses'], [{'start': 70, 'end': 100}])
            self.assertEqual(sum(s['end'] - s['start'] for s in j5['segments']), 30)
            self.assertEqual(j5['teams'] + j5['tools'], ['T1', 'T3', 'E1', 'E2'])
            self.assertFalse(row['eligible'])
            self.assertIn('G3', row['gate_reason'])

    def test_boundary_event_precedes_new_start(self):
        event = {'at': '08:40', 'type': 'tool_failure', 'tool': 'E1', 'minutes': 10}
        result = self.engine.compare(event)
        self.assertEqual(next(t['state'] for t in result['three_state'] if t['id'] == 'J2'), '尚未开始')
        for row in result['strategies']:
            if row['compliant']:
                self.assertGreaterEqual(next(p['start'] for p in row['plan'] if p['id'] == 'J2'), 50)

    def test_validator_rejects_corrupted_plans(self):
        def rejected(mutate):
            plan = deepcopy(self.engine.baseline)
            mutate(plan)
            self.assertTrue(self.engine.validate(plan, self.engine.tasks))
        rejected(lambda p: p.pop())
        rejected(lambda p: p[0].update(teams=['T2']))
        rejected(lambda p: p[0].update(tools=[]))
        rejected(lambda p: p[0].update(deadline_min=999))
        rejected(lambda p: p[1].update(start=10))
        rejected(lambda p: p[0]['segments'][0].update(end=25))
        rejected(lambda p: p[0].update(pauses=[{'start': 10, 'end': 20}]))

    def test_completed_history_cannot_be_rewritten(self):
        event = {'at': '09:10', 'type': 'tool_failure', 'tool': 'E1', 'minutes': 30}
        plan, _ = self.engine.build_plan('局部调整', event)
        j1 = next(p for p in plan if p['id'] == 'J1')
        j1['teams'] = ['T2']
        errors = self.engine.validate(plan, self.engine.tasks, event, self.engine.baseline)
        self.assertTrue(any('已执行' in error for error in errors))

    def test_150_seeds_all_rescheduled_plans_are_legal(self):
        for seed in range(150):
            with self.subTest(seed=seed):
                run = self.engine.run(seed)
                self.assertEqual(run['baseline_plan'], self.default['baseline_plan'])
                for event in run['events']:
                    for row in event['strategies']:
                        if row['name'] != '坚持原计划':
                            self.assertTrue(row['compliant'], row['violations'])
                            self.assertFalse(row['failed'])

    def test_seed_bounds(self):
        for seed in (-1, 2**32, 1.5, True):
            with self.assertRaises(ValueError):
                self.engine.draw(seed)
        self.assertEqual(len(self.engine.run(4294967295)['events']), 2)


if __name__ == '__main__':
    unittest.main()
