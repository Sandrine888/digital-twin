"""B 层：多资源 EDF、三策略、独立校验与 R9 评分。仅使用标准库。"""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import gcd
from pathlib import Path
import importlib.util
import json
import random

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / 'assets' / 'v0.3多资源版'
SCENARIO_PATH = ASSETS / 'scenario.json'
STRATEGIES = ('坚持原计划', '全盘重来', '局部调整')
PREFERENCE = {'坚持原计划': 0, '局部调整': 1, '全盘重来': 2}
WEIGHTS = {'按期完成数': .30, '总延误': .25, '计划修改次数': .25, '恢复时间': .20}
spec = importlib.util.spec_from_file_location('mro_a_generator', ASSETS / 'generator.py')
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def overlaps(a, b, c, d):
    return a < d and c < b


class Scheduler:
    def __init__(self, scenario=None):
        self.scenario = deepcopy(scenario) if scenario is not None else json.loads(SCENARIO_PATH.read_text(encoding='utf-8'))
        self.fingerprint = sha256(json.dumps(self.scenario, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        h, m = map(int, self.scenario['start'].split(':'))
        self.origin = h * 60 + m
        self.teams = {r['id']: set(r['qualification']) for r in self.scenario['resources']['teams']}
        self.tools = {r['id']: set(r['capabilities']) for r in self.scenario['resources']['tools']}
        self.tasks = [self.task(t) for t in self.scenario['tasks']]
        # 展示格仍为 A 的 10 min；运算步长取公约数，保留 15/25 min 工时。
        values = [self.scenario['slot_min']]
        for task in self.tasks:
            values.extend([task['duration'], task['earliest_min'], task['deadline_min']])
        for cfg in self.scenario['event_pool']:
            for key in ('duration', 'at_min', 'minutes', 'deadline_gap'):
                values.extend(cfg['options'].get(key, []))
        self.step = 0
        for value in values:
            self.step = gcd(self.step, value)
        self.step = max(1, self.step)
        self.horizon = 24 * 60
        self.baseline, failed = self.schedule(self.tasks, [], 0)
        if failed or self.validate(self.baseline, self.tasks):
            raise ValueError('初始场景无法生成合法计划：' + ', '.join(failed))

    def minute(self, text):
        h, m = map(int, text.split(':'))
        return h * 60 + m - self.origin

    def clock(self, value):
        h, m = divmod(self.origin + value, 60)
        return f'{h:02d}:{m:02d}'

    def task(self, source):
        task = deepcopy(source)
        task['earliest_min'] = self.minute(task['earliest'])
        task['deadline_min'] = self.minute(task['deadline'])
        return task

    def assignments(self, task):
        quals = task['qualifications']
        if len(quals) != task['teams_required']:
            return []
        choices = [[k for k in sorted(self.teams) if qual in self.teams[k]] for qual in quals]
        return [list(ids) for ids in product(*choices) if len(set(ids)) == len(ids)]

    def blocked(self, event):
        if event and event['type'] == 'tool_failure':
            at = self.minute(event['at'])
            return [(event['tool'], at, at + event['minutes'])]
        return []

    def schedule(self, todo, occupied, at, blocked=()):
        placed = deepcopy(occupied)
        pending = deepcopy(todo)
        failed = []
        while pending:
            known = {p['id'] for p in placed}
            ready = [t for t in pending if set(t['predecessor']) <= known]
            if not ready:
                failed.extend(t['id'] for t in pending)
                break
            task = min(ready, key=lambda t: (t['deadline_min'], t['priority'], t['id']))
            pending.remove(task)
            predecessors = [p['end'] for p in placed if p['id'] in task['predecessor']]
            first = max([at, task['earliest_min']] + predecessors)
            first = (first + self.step - 1) // self.step * self.step
            found = None
            for start in range(first, self.horizon - task['duration'] + 1, self.step):
                end = start + task['duration']
                if any(tool in task['tools'] and overlaps(start, end, b, e) for tool, b, e in blocked):
                    continue
                for teams in self.assignments(task):
                    resources = set(teams + task['tools'])
                    if any(resources & set(p['teams'] + p['tools']) and overlaps(start, end, p['start'], p['end']) for p in placed):
                        continue
                    found = dict(task, start=start, end=end, teams=teams,
                                 segments=[{'start': start, 'end': end}], pauses=[])
                    break
                if found:
                    placed.append(found)
                    break
            if not found:
                failed.append(task['id'])
        return sorted(placed, key=lambda p: (p['start'], p['id'])), failed

    def validate(self, plan, required, event=None, baseline=None):
        """从原任务定义独立验证工时、完整性、资质、资源、时间窗与中断续做。"""
        violations = []
        expected = {t['id']: t for t in required}
        lookup = {p['id']: p for p in plan}
        if len(lookup) != len(plan):
            violations.append('任务编号重复')
        for tid in expected.keys() - lookup.keys():
            violations.append(f'{tid} 漏排' + ('（适航必检）' if tid == 'J6' else ''))
        for p in plan:
            t = expected.get(p['id'])
            if not t:
                violations.append(f"{p['id']} 不是本轮任务")
                continue
            prefix = p['id'] + '：'
            if p['start'] < t['earliest_min'] or p['end'] <= p['start']:
                violations.append(prefix + '开始早于 earliest 或时间无效')
            if any(p.get(key) != value for key, value in t.items()):
                violations.append(prefix + '任务字段与 A 的原始定义不符')
            if p['teams'] not in self.assignments(t):
                violations.append(prefix + '班组数量或资质不匹配')
            for tool in t['tools']:
                if tool not in self.tools or not self.tools[tool].intersection(t['qualifications']):
                    violations.append(prefix + f'{tool} 工具能力不足')
            if any(pid not in lookup or lookup[pid]['end'] > p['start'] for pid in t['predecessor']):
                violations.append(prefix + '违反工序前置')
            segments = p['segments']
            if sum(s['end'] - s['start'] for s in segments) != t['duration']:
                violations.append(prefix + '实际执行工时不完整')
            if not segments or segments[0]['start'] != p['start'] or segments[-1]['end'] != p['end']:
                violations.append(prefix + '执行分段与占用区间不一致')
            for i, segment in enumerate(segments):
                if segment['end'] <= segment['start'] or (i and segment['start'] < segments[i - 1]['end']):
                    violations.append(prefix + '执行分段重叠或无效')
                for tool, b, e in self.blocked(event):
                    if tool in t['tools'] and overlaps(segment['start'], segment['end'], b, e):
                        violations.append(prefix + f'{tool} 故障期间仍在执行')
            for previous, following in zip(segments, segments[1:]):
                gap = (previous['end'], following['start'])
                if not any(tool in t['tools'] and gap == (b, e) for tool, b, e in self.blocked(event)):
                    violations.append(prefix + '出现无依据的执行中断')
            expected_pauses = [{'start': a['end'], 'end': b['start']}
                               for a, b in zip(segments, segments[1:])]
            if p['pauses'] != expected_pauses:
                violations.append(prefix + '暂停标记与实际执行分段不一致')
        for i, a in enumerate(plan):
            for b in plan[i + 1:]:
                shared = set(a['teams'] + a['tools']) & set(b['teams'] + b['tools'])
                if shared and overlaps(a['start'], a['end'], b['start'], b['end']):
                    violations.append(f"{' / '.join(sorted(shared))} 冲突：{a['id']} 与 {b['id']}")
        if event and baseline:
            at = self.minute(event['at'])
            for before in baseline:
                after = lookup.get(before['id'])
                if before['start'] >= at or not after:
                    continue
                if before['teams'] != after['teams'] or before['start'] != after['start']:
                    violations.append(before['id'] + '：已执行部分被改写')
                past_before = [(s['start'], min(s['end'], at)) for s in before['segments'] if s['start'] < at]
                past_after = [(s['start'], min(s['end'], at)) for s in after['segments'] if s['start'] < at]
                if past_before != past_after:
                    violations.append(before['id'] + '：扰动之前的执行历史被改写')
                interrupted = (event['type'] == 'tool_failure' and event['tool'] in before['tools']
                               and before['start'] < at < before['end'])
                if not interrupted and any(before[k] != after[k] for k in ('end', 'segments', 'tools', 'pauses')):
                    violations.append(before['id'] + '：已完成或未受故障影响的在执行任务不得改排')
                if interrupted:
                    resume = at + event['minutes']
                    expected_segments = [{'start': before['start'], 'end': at},
                                         {'start': resume, 'end': before['end'] + event['minutes']}]
                    if after['segments'] != expected_segments or after['end'] != before['end'] + event['minutes']:
                        violations.append(before['id'] + '：未按工具恢复时刻续做剩余工时')
        return list(dict.fromkeys(violations))

    def build_plan(self, mode, event):
        at = self.minute(event['at'])
        new = [self.task(event['task'])] if event['type'] == 'insert_task' else []
        if mode == '坚持原计划':
            tail = max([at] + [p['end'] for p in self.baseline])
            return self.schedule(new, self.baseline, tail)
        fixed, future = [], []
        for original in self.baseline:
            p = deepcopy(original)
            # 事件先于同一时刻的新任务开工生效；已经开工的非故障任务不抢占。
            if p['end'] <= at or p['start'] < at:
                if event['type'] == 'tool_failure' and event['tool'] in p['tools'] and p['start'] < at < p['end']:
                    resume = at + event['minutes']
                    p['segments'] = [{'start': p['start'], 'end': at}, {'start': resume, 'end': p['end'] + event['minutes']}]
                    p['pauses'] = [{'start': at, 'end': resume}]
                    p['end'] += event['minutes']
                fixed.append(p)
            else:
                future.append(p)
        if mode == '全盘重来':
            return self.schedule([self.task(t) for t in future] + new, fixed, at, self.blocked(event))
        touched_tools = set(new[0]['tools']) if new else {event['tool']}
        touched_teams = {r for t in new for choice in self.assignments(t) for r in choice}
        affected = {p['id'] for p in future if set(p['tools']) & touched_tools or set(p['teams']) & touched_teams}
        # 中断造成的资源占用延长，也会直接波及原本冻结的后续任务。
        for p in future:
            if any(set(p['teams'] + p['tools']) & set(f['teams'] + f['tools']) and overlaps(p['start'], p['end'], f['start'], f['end']) for f in fixed):
                affected.add(p['id'])
        while True:
            more = {p['id'] for p in future if set(p['predecessor']) & affected}
            if more <= affected:
                break
            affected |= more
        keep = fixed + [p for p in future if p['id'] not in affected]
        todo = [self.task(p) for p in future if p['id'] in affected] + new
        return self.schedule(todo, keep, at, self.blocked(event))

    def evaluate(self, name, plan, failed, event):
        at = self.minute(event['at'])
        required = self.tasks + ([self.task(event['task'])] if event['type'] == 'insert_task' else [])
        violations = self.validate(plan, required, event, self.baseline)
        originals = {t['id']: t for t in self.baseline}
        changed = [p for p in plan if p['id'] in originals and any(p[k] != originals[p['id']][k] for k in ('start', 'end', 'teams', 'tools', 'segments'))]
        delay_detail = [{'id': p['id'], 'minutes': max(0, p['end'] - p['deadline_min']), 'criticality': 5 - p['priority']} for p in plan if p['end'] > p['deadline_min']]
        delay = sum(d['minutes'] for d in delay_detail)
        weighted_delay = sum(d['minutes'] * d['criticality'] for d in delay_detail)
        ontime = sum(p['end'] <= p['deadline_min'] for p in plan)
        starts = [s['start'] for p in changed for s in p['segments'] if s['start'] >= at]
        last = max(starts, default=at) if changed else max([at] + [p['end'] for p in plan])
        recovery_slot = self.scenario['slot_min']
        recovery = max(0, (last - at + recovery_slot - 1) // recovery_slot * recovery_slot)
        norm = {'按期完成数': ontime / len(required) * 100,
                '总延误': max(0, 100 - weighted_delay * 2),
                '计划修改次数': max(0, 100 - len(changed) * 10),
                '恢复时间': max(0, 100 - recovery * 2)}
        raw = {'按期完成数': f'{ontime}/{len(required)}', '总延误': f'{delay} min（加权 {weighted_delay}）',
               '计划修改次数': str(len(changed)), '恢复时间': f'{recovery} min'}
        formulas = {'按期完成数': '按期数 ÷ 本轮任务总数 × 100', '总延误': 'max(0, 100 − Σ(超期分钟 × (5−priority)) × 2)',
                    '计划修改次数': 'max(0, 100 − 原有任务改动数 × 10)', '恢复时间': 'max(0, 100 − 恢复分钟 × 2)'}
        breakdown = [{'metric': k, 'raw': raw[k], 'normalized': round(norm[k], 4), 'weight': w,
                      'weighted': round(norm[k] * w, 4), 'formula': formulas[k]} for k, w in WEIGHTS.items()]
        score = round(sum(b['weighted'] for b in breakdown), 1)
        compliant = not violations and not failed
        return {'name': name, 'plan': plan, 'failed': failed, 'violations': violations,
                'compliant': compliant, 'raw_score': score, 'score': score if compliant else 0,
                'metrics': {'delay': delay, 'weighted_delay': weighted_delay, 'ontime': ontime,
                            'total': len(required), 'changes': len(changed), 'recovery': recovery},
                'changed_tasks': [p['id'] for p in changed], 'score_breakdown': breakdown,
                'delay_detail': delay_detail}

    def compare(self, event):
        at = self.minute(event['at'])
        rows = []
        for mode in STRATEGIES:
            plan, failed = self.build_plan(mode, event)
            rows.append(self.evaluate(mode, plan, failed, event))
        legal = [r for r in rows if r['compliant']]
        best_ontime = max((r['metrics']['ontime'] for r in legal), default=0)
        for row in rows:
            reasons = []
            if not row['compliant']:
                reasons.append('一票否决：' + '；'.join(row['violations']))
            else:
                if row['metrics']['delay'] > 30:
                    reasons.append('G1：总延误超过 30 min')
                if row['metrics']['ontime'] < best_ontime:
                    reasons.append('G2：按期完成数低于本轮合规方案最大值')
                critical = [d['id'] for d in row['delay_detail'] if d['criticality'] >= 3]
                if critical:
                    reasons.append('G3：关键任务超期 ' + '、'.join(critical))
            row['eligible'] = not reasons
            row['gate_reason'] = '；'.join(reasons) or '通过 G1 / G2 / G3 推荐门槛'
        ranked = sorted(rows, key=lambda r: (not r['compliant'], -r['score'], PREFERENCE[r['name']]))
        for i, row in enumerate(ranked, 1):
            row['rank'] = i if row['compliant'] else None
        eligible = [r for r in ranked if r['eligible']]
        winner = eligible[0] if eligible else None
        states = []
        for p in self.baseline:
            state = '已完成' if p['end'] <= at else ('正在执行' if p['start'] < at else '尚未开始')
            interrupted = state == '正在执行' and event['type'] == 'tool_failure' and event['tool'] in p['tools']
            note = '工具故障，中断等待后续做；所需班组和工具随任务保留' if interrupted else ('已执行部分冻结' if state != '尚未开始' else '等待开始')
            states.append({'id': p['id'], 'name': p['name'], 'state': state, 'note': note})
        if event['type'] == 'insert_task':
            states.append({'id': event['task']['id'], 'name': event['task']['name'], 'state': '尚未开始', 'note': '本轮新增任务'})
        label = (f"{event['at']} 插入 {event['task']['id']} · {event['task']['duration']} min" if event['type'] == 'insert_task' else f"{event['at']} {event['tool']} 失效 {event['minutes']} min")
        return {'event': deepcopy(event), 'label': label, 'at_min': at, 'strategies': ranked, 'three_state': states,
                'recommended': winner['name'] if winner else None,
                'reason': ('通过推荐门槛的方案中得分最高；同分按坚持原计划、局部调整、全盘重来排序。' if winner else
                           ('本轮无方案通过推荐门槛；合规方案与分数照实保留。' if legal else '本轮无可行方案；三策略均未通过合规校验。'))}

    def draw(self, seed):
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 4294967295:
            raise ValueError('seed 必须是 0～4294967295 的整数')
        rng = random.Random(seed)
        enabled = [cfg for cfg in self.scenario['event_pool'] if cfg.get('enabled')]
        if len(enabled) < 2:
            raise ValueError('启用的扰动类型不足 2 类')
        events = []
        for cfg in rng.sample(enabled, 2):
            if cfg['type'] not in generator.BUILDERS:
                raise ValueError('A 的生成器尚未实现：' + cfg['type'])
            events.append(generator.BUILDERS[cfg['type']](rng, cfg, self.scenario['start']))
        return {'seed': seed, 'drawn_events': sorted(events, key=lambda e: e['at']),
                'note': '每个事件独立作用于同一基线；每个事件的三策略共享完全相同的输入。'}

    @lru_cache(maxsize=64)
    def run(self, seed):
        round_data = self.draw(seed)
        return {'seed': seed, 'scenario_hash': self.fingerprint, 'scenario': self.scenario,
                'start': self.scenario['start'], 'step_min': self.step, 'display_slot_min': self.scenario['slot_min'],
                'recovery_slot_min': self.scenario['slot_min'],
                'weights': WEIGHTS, 'baseline_plan': self.baseline, 'round': round_data,
                'events': [self.compare(event) for event in round_data['drawn_events']],
                'gate': {'G1': '总延误 ≤ 30 min', 'G2': '按期数达到合规方案最大值', 'G3': '关键程度 ≥ 3 的任务不得超期'},
                'scoring_version': 'R9：延误按 5−priority 加权；零改动恢复时间计至实际收工'}
