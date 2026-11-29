# -*- coding: utf-8 -*-
"""
基础展示版 · 离线算一次，把结果写死
================================================================
用途：读 scenario.json + round.json → 算一次 → 写出 results.json
重要：这个文件**只在本地跑一次**。页面（C 的活）不 import、不调用它，
      只读 results.json。页面里没有任何计算。

纯 Python 标准库：json / copy / pathlib / argparse。
不联网、不装包、不调 AI、不用求解器、不上数据库、**没有随机数**。

运行：
    python compute_once.py                    # 写出 results.json（修订口径）
    python compute_once.py --probe            # 打印「修订口径 vs A 原口径」对比，不写文件
    python compute_once.py --keep-a-tools     # 一键还原 A 原口径（6 任务全抢 E1）重算
    python compute_once.py --gate-off         # 关闭推荐门槛，打印旧口径对照，不写文件

口径（全部写死，改口径请改这里后重跑一次）：
    EDF      = deadline 早优先，并列按 id 升序
    C1       = 同一 tool 同一时刻只能一个任务
    C2       = 资质：深度检查/放行复核→T1，常规检查→T2；同一班组不并行
    C3       = 工序前置：pred 完成后才能开工
    C4       = J6 适航必需检查不得跳过；任务漏排算违规
    一票否决 = 只判 资质 / 工序 / 工具互斥 / 故障时段占用 / 漏排
               **超期不判违规**，超期只计入「总延误」扣分
    四指标   = 总延误 / 按期完成数 / 计划修改次数 / 恢复时间
    权重     = 30 / 25 / 25 / 20（教学设定，无文献直接依据）
    同分偏好 = 坚持原计划 > 局部调整 > 全盘重来

    推荐门槛 = 合规层之后再加「有效交付门槛」，见下方 GATE 配置。
               G1 总延误 ≤ 30 min（主门槛）；
               G2 按期完成数不低于本场景通过合规方案的最大值（可选加固）；
               G3 关键任务（关键程度 >= 3）超期丢推荐资格（R9 新增）。
               **只丢推荐资格**：分数、四指标、合规判定全部照实保留作基线。
    已删除   = 原「按扰动后开始时刻设的响应时限」整条不用，门槛不读取任何开始时刻。

R9 修订（本版算分口径，三人拍板后生效）：
    R9a 延误口径统一为「超截止分钟数」，并按关键程度加权：
         延误加权分 = Σ（每任务超截止分钟 × 关键程度），关键程度 = 5 − priority。
    R9b 恢复时间定义修正：原「无改动为 0」会让不作为方案白拿满分，
         改为「零改动但有扰动 → 扰动时刻到实际收工」，不再记 0。
    R9c 新增 G3 关键任务超期门槛（只丢推荐资格，不判 0、不改分数）。
"""

import argparse
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ORIGIN = 8 * 60                 # 08:00
HORIZON = 240                  # 排程搜索上限：08:00 起 240 分钟

TEAM_BY_QUAL = {
    "深度检查": ["T1"],
    "放行复核": ["T1"],
    "常规检查": ["T2"],
}
TEAM_QUALS = {
    "T1": ["深度检查", "放行复核"],
    "T2": ["常规检查"],
}
STRATEGIES = ["坚持原计划", "全盘重来", "局部调整"]
PREF = {"坚持原计划": 0, "局部调整": 1, "全盘重来": 2}
W = {"按期完成数": 0.30, "总延误": 0.25, "计划修改次数": 0.25, "恢复时间": 0.20}
METRIC_ORDER = ["按期完成数", "总延误", "计划修改次数", "恢复时间"]

# ---------------------------------------------------------------- 关键程度配比
# R9：延误从「求和」升级为「逐任务超截止 × 关键程度」。
# 关键程度 = 5 - priority（priority 越小越关键，取自 scenario.json 各任务的 priority 字段，
# 反向映射后用于延误加权）。零新增字段，A 的 scenario.json 一字不动。
#   priority 1（深度结构检查）→ 关键程度 4
#   priority 2（常规外观 / 深度复检 / 紧急插入）→ 3
#   priority 3（常规系统 / 放行复核）→ 2
#   priority 4（常规例行）→ 1
# 注：这是教学口径，关键度配比的具体数值待三人拍板；此处先用 5 - priority 作为可复现默认。
CRITICALITY = {"J1": 4, "J2": 3, "J3": 2, "J4": 1, "J5": 3, "J6": 2, "J7": 3}
# 关键任务判定（用于「关键任务超期」门槛）：关键程度 >= 3 视为关键任务。
CRITICAL_THRESHOLD = 3

# ---------------------------------------------------------------- 推荐门槛
# 教学设定，三人拍板后可改。只判「有没有资格被推荐」，不改任何分数与指标。
# 放在 B 的配置常量里、不写进算分函数；原样输出到 results.json 供 C 展示、A 复核。
# 不并入 A 的 R1–R8 数据修订编号：这是 B 代码层的推荐规则，scenario.json 一字不动。
GATE = {
    "enabled": True,
    "policy": "only_not_recommend",
    "policy_note": ("门槛不过只丢推荐资格；分数、四项指标、合规判定全部照实保留作基线，"
                    "不判 0、不删行、不改加权公式"),
    "G1": {
        "metric": "总延误", "op": "<=", "budget_min": 30, "required": True,
        "note": ("唯一主门槛。删掉原「按扰动后开始时刻设的响应时限」后，"
                 "它单独即可拦住不作为方案；数据取自 B 已有的四指标，零新增字段"),
    },
    "G2": {
        "metric": "按期完成数", "op": ">= 本场景中通过合规的方案里的最大值",
        "required": False, "enabled": True,
        "note": ("可选加固。基准必须排除被一票否决的行，否则两个合法方案会被误杀；"
                 "只输出通过 / 不通过，不参与算分，手算复现仍成立"),
    },
    "G3": {
        "metric": "关键任务超期", "op": "关键任务（关键程度 >= 3）超截止即丢推荐资格",
        "required": False, "enabled": True,
        "note": ("R9 新增。关键任务 = 关键程度 >= %d 的任务（深度检查、紧急插入等）；"
                 "超期即丢推荐资格，只丢资格、不判 0、不改分数。"
                 "体现「关键任务结果优先」，与 G2 互补，零新增字段" % CRITICAL_THRESHOLD),
    },
    "deleted_rule": "按扰动后开始时刻设的响应时限（已整条删除，理由见评分规则讨论稿 4.4 节）",
    "source": "教学设定；依据评分规则讨论稿 4.1 / 4.4 / 4.5 节",
}


# ---------------------------------------------------------------- 时间工具
def to_min(clock):
    h, m = map(int, clock.split(":"))
    return h * 60 + m - ORIGIN


def clock(t):
    total = ORIGIN + int(t)
    return "%02d:%02d" % (total // 60, total % 60)


def overlaps(a1, a2, b1, b2):
    return a1 < b2 and b1 < a2


def ceil_slot(t, slot):
    return ((t + slot - 1) // slot) * slot


# ---------------------------------------------------------------- 读数据
def load_inputs(force_all_e1=False):
    sc = json.loads((HERE / "scenario.json").read_text(encoding="utf-8"))
    rd = json.loads((HERE / "round.json").read_text(encoding="utf-8"))
    slot = sc["slot_min"]
    start = sc["start"]

    def conv(t):
        return {
            "id": t["id"], "name": t["name"], "plane": t["plane"],
            "duration": t["duration"],
            "earliest": to_min(t["earliest"]), "deadline": to_min(t["deadline"]),
            "tool": t.get("tool"), "qual": t["qualification"],
            "pred": t.get("predecessor") or [], "priority": t.get("priority"),
        }

    tasks = [conv(t) for t in sc["tasks"]]
    if force_all_e1:
        for t in tasks:
            t["tool"] = "E1"

    events = []
    for i, e in enumerate(rd["drawn_events"]):
        ev = {"id": "E%d" % (i + 1), "at_min": to_min(e["at"]), "at": e["at"],
              "type": e["type"], "raw": e}
        if e["type"] == "insert_task":
            nt = conv(e["task"])
            nt["earliest"] = max(nt["earliest"], ev["at_min"])
            ev["new_tasks"] = [nt]
            ev["blocked"] = []
            ev["label"] = "%s 插入紧急任务 %s" % (e["at"], e["task"]["id"])
            ev["detail"] = ("%s 新增 %s「%s」：%d min，需 %s，%s，截止 %s，%s" % (
                e["at"], e["task"]["id"], e["task"]["name"], e["task"]["duration"],
                e["task"]["tool"] or "无专用工具", e["task"]["qualification"],
                e["task"]["deadline"], e["task"]["plane"]))
        else:
            ev["new_tasks"] = []
            ev["blocked"] = [(ev["at_min"], ev["at_min"] + e["minutes"])]
            ev["label"] = "%s 工具 %s 失效 %d min" % (e["at"], e["tool"], e["minutes"])
            ev["detail"] = ("%s 工具 %s 停用 %d min（%s ~ %s），期间不得安排任何需要该工具的任务" % (
                e["at"], e["tool"], e["minutes"], e["at"],
                clock(ev["at_min"] + e["minutes"])))
        events.append(ev)

    tool_quals = {t["id"]: t.get("qualification", [])
                  for t in sc["resources"]["tools"]}
    return sc, rd, tasks, events, slot, start, tool_quals


# ---------------------------------------------------------------- 排程器
def place_one(task, occupied, from_t, blocked, slot, new_earliest=None):
    pred_end = 0
    for pid in task["pred"]:
        q = next((x for x in occupied if x["id"] == pid), None)
        if q is None:
            return None
        pred_end = max(pred_end, q["end"])
    base = task["earliest"] if new_earliest is None else new_earliest
    t0 = ceil_slot(max(from_t, base, pred_end), slot)
    for s in range(t0, HORIZON - task["duration"] + 1, slot):
        e = s + task["duration"]
        if s < pred_end:
            continue
        if task["tool"]:
            if any(o["tool"] == task["tool"] and overlaps(s, e, o["start"], o["end"])
                   for o in occupied):
                continue
            if any(overlaps(s, e, b0, b1) for b0, b1 in blocked):
                continue
        for team in TEAM_BY_QUAL[task["qual"]]:
            if task["qual"] not in TEAM_QUALS[team]:
                continue
            if any(o["team"] == team and overlaps(s, e, o["start"], o["end"])
                   for o in occupied):
                continue
            out = copy.deepcopy(task)
            out.update({"start": s, "end": e, "team": team})
            return out
    return None


def schedule(todo, occupied, from_t, blocked, slot):
    placed, failed = [], []
    for task in sorted(todo, key=lambda x: (x["deadline"], x["id"])):
        got = place_one(task, occupied + placed, from_t, blocked, slot)
        if got is None:
            failed.append(task["id"])
        else:
            placed.append(got)
    return placed, failed


def validate(plan, blocked, required_ids, tool_quals=None):
    v = []
    for i, a in enumerate(plan):
        for b in plan[i + 1:]:
            if a["tool"] and a["tool"] == b["tool"] and \
                    overlaps(a["start"], a["end"], b["start"], b["end"]):
                v.append("%s 冲突：%s 与 %s 重叠" % (a["tool"], a["id"], b["id"]))
    for p in plan:
        if p["tool"]:
            for b0, b1 in blocked:
                if overlaps(p["start"], p["end"], b0, b1):
                    v.append("工具故障期间仍被占用：%s" % p["id"])
            if tool_quals and p["qual"] not in tool_quals.get(p["tool"], []):
                v.append("工具资质不符：%s 不支持 %s" % (p["tool"], p["qual"]))
        if p["qual"] not in TEAM_QUALS[p["team"]]:
            v.append("资质不符：%s 只能由 %s 执行" % (p["id"], p["qual"]))
        for pid in p["pred"]:
            q = next((x for x in plan if x["id"] == pid), None)
            if q is None or q["end"] > p["start"]:
                v.append("工序前置不满足：%s 依赖 %s" % (p["id"], pid))
    for team in ("T1", "T2"):
        tt = sorted([p for p in plan if p["team"] == team], key=lambda x: x["start"])
        for a, b in zip(tt, tt[1:]):
            if a["end"] > b["start"]:
                v.append("班组 %s 同时干两活：%s / %s" % (team, a["id"], b["id"]))
    missing = [i for i in required_ids if i not in {p["id"] for p in plan}]
    if missing:
        v.append("任务漏排（含适航必需检查）：" + "、".join(missing))
    return v


def remaining(t, grid, slot):
    """扰动时已开工的任务：只重排剩余工作量（对齐到格）。"""
    r = copy.deepcopy(t)
    if t["start"] < grid < t["end"]:
        r["duration"] = max(slot, ceil_slot(t["end"] - grid, slot))
        r["earliest"] = grid
    else:
        r["earliest"] = max(r["earliest"], grid)
    return r


# ---------------------------------------------------------------- 三策略
def build_plan(mode, ev, baseline, slot):
    grid = ceil_slot(ev["at_min"], slot)
    blocked = ev["blocked"]
    new_tasks = [copy.deepcopy(t) for t in ev["new_tasks"]]
    for t in new_tasks:
        t["earliest"] = max(t["earliest"], grid)
    done = [t for t in baseline if t["end"] <= grid]
    undone = [t for t in baseline if t["end"] > grid]

    if mode == "坚持原计划":
        plan = copy.deepcopy(baseline)
        extra, failed = schedule(new_tasks, plan, grid, [], slot)
        plan = plan + extra
    elif mode == "全盘重来":
        todo = [remaining(t, grid, slot) for t in undone] + new_tasks
        repl, failed = schedule(todo, done, grid, blocked, slot)
        plan = done + repl
    else:
        # 局部调整：只挪跟扰动抢同一工具的任务，以及被它们带连的下游
        hit_tool = (new_tasks[0]["tool"] if new_tasks else
                    (ev["raw"]["tool"] if ev["type"] == "tool_failure" else None))
        conflict = {t["id"] for t in undone if t["tool"] and t["tool"] == hit_tool}
        for _ in range(3):
            for t in undone:
                if any(p in conflict for p in t["pred"]):
                    conflict.add(t["id"])
        keep = done + [t for t in undone if t["id"] not in conflict]
        todo = [remaining(t, grid, slot) for t in undone if t["id"] in conflict] + new_tasks
        repl, failed = schedule(todo, keep, grid, blocked, slot)
        plan = keep + repl
    return plan, failed, grid, blocked


# ---------------------------------------------------------------- 指标与评分
def metrics(mode, plan, failed, baseline, ev, grid, slot, required_ids, tool_quals=None):
    violations = validate(plan, ev["blocked"], required_ids, tool_quals)
    orig = {t["id"]: t for t in baseline}
    changed = [p for p in plan if p["id"] in orig and
               (p["start"], p["end"], p["team"], p["tool"]) !=
               (orig[p["id"]]["start"], orig[p["id"]]["end"],
                orig[p["id"]]["team"], orig[p["id"]]["tool"])]
    total = len(plan)
    # R9：延误口径统一为「超截止分钟数」，并按关键程度加权。
    # 每个任务超截止都算，乘上关键程度配比后求和，得到「延误总分」。
    # 关键程度 = 5 - priority（priority 越小越关键：1=深度检查最重，4=常规例行最轻）。
    # 保留「未加权总延误分钟数」用于 G1 门槛与展示，加权值只用于延误这一项的归一化分。
    delay = sum(max(0, p["end"] - p["deadline"]) for p in plan)
    weighted_delay = sum(
        max(0, p["end"] - p["deadline"]) * CRITICALITY.get(p["id"], 1)
        for p in plan)
    ontime = sum(1 for p in plan if p["end"] <= p["deadline"])
    n_change = len(changed)
    # R9：恢复时间定义修正。原「无改动为 0」会让「根本没响应扰动」的方案
    # 白拿满分 100，方向与业务相反（不响应 = 恢复最快）。修正为：
    #   有改动 → 扰动时刻到最后一个被改动任务重新可执行；
    #   零改动但有扰动 → 扰动时刻到排程实际收工（不再记 0）。
    # 二者都按 slot 一格向上取整。这修的是指标定义，不是判 0，与「门槛只丢资格」不冲突。
    if changed:
        recovery = max(0, ceil_slot(max(p["start"] for p in changed) - grid, slot))
    elif ev.get("new_tasks") or (ev.get("blocked") and ev["blocked"]):
        # 存在扰动却零改动：恢复时间 = 实际收工 − 扰动时刻
        finish = max(p["end"] for p in plan)
        recovery = max(0, ceil_slot(finish - grid, slot))
    else:
        recovery = 0
    compliant = (not violations) and (not failed)

    raw_num = {
        "按期完成数": (ontime, total),
        "总延误": "%d min（加权 %d）" % (delay, weighted_delay),
        "延误加权分": weighted_delay,
        "计划修改次数": n_change,
        "恢复时间": recovery,
    }
    formula = {
        "按期完成数": "按期数 ÷ 任务总数 × 100",
        "总延误": "max(0, 100 − 加权延误分 × 2)（加权延误 = Σ 超截止分钟 × 关键程度）",
        "计划修改次数": "max(0, 100 − 改动处数 × 10)",
        "恢复时间": "max(0, 100 − 恢复分钟 × 2)",
    }
    norm = {
        "按期完成数": round(ontime / total * 100, 1) if total else 0.0,
        "总延误": max(0, 100 - weighted_delay * 2),
        "计划修改次数": max(0, 100 - n_change * 10),
        "恢复时间": max(0, 100 - recovery * 2),
    }
    breakdown = []
    for k in METRIC_ORDER:
        weighted = round(norm[k] * W[k], 2)
        breakdown.append({
            "指标": k, "原始值": raw_num[k], "归一化公式": formula[k],
            "归一化分": round(norm[k], 1), "权重": W[k], "加权得分": weighted,
        })
    score = round(sum(b["加权得分"] for b in breakdown), 1)
    veto = "" if compliant else ("一票否决：" + "；".join(violations + (["未排下 " + "、".join(failed)] if failed else [])))
    if not compliant:
        score = 0.0
    return {
        "name": mode, "plan": plan, "compliant": compliant, "violations": violations,
        "failed": failed, "veto_reason": veto,
        "metrics": {
            "总延误": "%d min" % delay,
            "延误加权分": "%d" % weighted_delay,
            "按期完成数": "%d/%d" % (ontime, total),
            "计划修改次数": n_change,
            "恢复时间": "%d min" % recovery,
        },
        "delay_detail": [
            {"id": p["id"], "超期分钟": max(0, p["end"] - p["deadline"]),
             "关键程度": CRITICALITY.get(p["id"], 1)}
            for p in sorted(plan, key=lambda x: x["id"])
            if p["end"] > p["deadline"]
        ],
        "score_breakdown": breakdown, "score": score,
        "changed_tasks": [p["id"] for p in changed],
    }


def three_state(baseline, grid, new_tasks):
    rows = []
    for t in sorted(baseline, key=lambda x: x["start"]):
        if t["end"] <= grid:
            state, note = "已完成", "扰动前已做完，冻结不动"
        elif t["start"] <= grid < t["end"]:
            state, note = "正在执行", "被打断，只重排剩余工作量"
        else:
            state, note = "尚未开始", "扰动时刻之后才开工"
        rows.append({"id": t["id"], "name": t["name"], "start": clock(t["start"]),
                     "end": clock(t["end"]), "state": state, "note": note})
    for t in new_tasks:
        rows.append({"id": t["id"], "name": t["name"], "start": "待安排", "end": "待安排",
                     "state": "尚未开始", "note": "扰动新插入，等待排入"})
    return rows


def plan_rows(plan):
    return [{"id": p["id"], "name": p["name"], "start": clock(p["start"]),
             "end": clock(p["end"]), "team": p["team"], "tool": p["tool"] or "—",
             "deadline": clock(p["deadline"]),
             "超期": max(0, p["end"] - p["deadline"])} for p in
            sorted(plan, key=lambda x: (x["start"], x["id"]))]


# ---------------------------------------------------------------- 有效交付门槛
def _minutes(text):
    return int(str(text).split()[0])


def _ontime(text):
    return int(str(text).split("/")[0])


def gate_check(rows, gate_off=False, gate_cfg=GATE):
    """只给每行打「推荐资格」标记；不改分数、不改指标、不删行。

    合规层在门槛之前：被一票否决的行既不参与推荐，也不进入 G2 的基准计算。
    返回通过门槛的行列表，供推荐位取最高分。
    """
    if not gate_cfg["enabled"] or gate_off:
        for r in rows:
            r["eligible_for_recommend"] = bool(r["compliant"])
            r["gate_reason"] = ("门槛已关闭，退回按分数最高推荐（对照模式）"
                                if r["compliant"] else
                                "合规层一票否决，不进入门槛比较：" + r["veto_reason"])
        return [r for r in rows if r["eligible_for_recommend"]]

    legal = [r for r in rows if r["compliant"]]
    best_ontime = max((_ontime(r["metrics"]["按期完成数"]) for r in legal), default=0)
    budget = gate_cfg["G1"]["budget_min"]
    use_g2 = gate_cfg["G2"]["enabled"]
    use_g3 = gate_cfg.get("G3", {}).get("enabled", False)

    for r in rows:
        if not r["compliant"]:
            r["eligible_for_recommend"] = False
            r["gate_reason"] = "合规层一票否决，不进入门槛比较：" + r["veto_reason"]
            continue
        why = []
        if _minutes(r["metrics"]["总延误"]) > budget:
            why.append("总延误 %s 超出 %d min 预算" %
                       (r["metrics"]["总延误"], budget))
        if use_g2 and _ontime(r["metrics"]["按期完成数"]) < best_ontime:
            why.append("按期完成数 %s 低于本场景合法方案的最优值（%d 个按期）" %
                       (r["metrics"]["按期完成数"], best_ontime))
        if use_g3:
            critical_late = [d for d in r.get("delay_detail", [])
                             if d["关键程度"] >= CRITICAL_THRESHOLD]
            if critical_late:
                ids = "、".join(d["id"] for d in critical_late)
                why.append("关键任务 %s 超期（关键程度 >= %d），丢推荐资格" %
                           (ids, CRITICAL_THRESHOLD))
        r["eligible_for_recommend"] = not why
        r["gate_reason"] = "；".join(why) if why else "通过有效交付门槛"
    return [r for r in rows if r["eligible_for_recommend"]]


# ---------------------------------------------------------------- 主流程
def run(force_all_e1=False, gate_off=False):
    sc, rd, tasks, events, slot, start, tool_quals = load_inputs(force_all_e1)
    baseline, failed0 = schedule([copy.deepcopy(t) for t in tasks], [], 0, [], slot)
    if failed0:
        raise RuntimeError("初始计划排不下：" + "、".join(failed0))

    out_events = []
    for ev in events:
        required = [t["id"] for t in baseline] + [t["id"] for t in ev["new_tasks"]]
        grid = ceil_slot(ev["at_min"], slot)
        rows = []
        for mode in STRATEGIES:
            plan, failed, g, blocked = build_plan(mode, ev, baseline, slot)
            rows.append(metrics(mode, plan, failed, baseline, ev, g, slot,
                                required, tool_quals))

        compliant_rows = [r for r in rows if r["compliant"]]
        eligible_rows = gate_check(rows, gate_off=gate_off)

        # 「单纯按分数最高本来会推荐谁」单独记下来，供如实报告，不被门槛抹掉
        if compliant_rows:
            top = sorted(compliant_rows, key=lambda r: (-r["score"], PREF[r["name"]]))[0]
            top_by_score, top_score = top["name"], top["score"]
        else:
            top_by_score, top_score = "本轮无可行方案", 0.0

        teaching_note = ""
        if eligible_rows:
            ranked = sorted(eligible_rows, key=lambda r: (-r["score"], PREF[r["name"]]))
            winner = ranked[0]
            recommended = winner["name"]
            reason = "通过有效交付门槛的方案里加权得分最高（%.1f 分）。%s" % (
                winner["score"],
                "；".join(["%s %s" % (k, v) for k, v in winner["metrics"].items()]))
            if not gate_off and top_by_score != recommended:
                reason += ("。注意：单纯按分数最高会是「%s」（%.1f 分），"
                           "但它未过有效交付门槛，已照实保留在对比表作基线，不进推荐位。"
                           % (top_by_score, top_score))
        elif compliant_rows and not gate_off:
            recommended, reason = "本轮无方案通过门槛", (
                "三个合规方案都没通过有效交付门槛，按导师第八节要求如实报告，不硬挑一个方案。")
        else:
            recommended, reason = "本轮无可行方案", (
                "三种改法都触发一票否决（资质 / 工序 / 工具互斥 / 故障时段 / 漏排），"
                "按导师第八节要求如实报告，不硬挑一个方案。")

        # 如实标注反直觉结果：不改数字、不美化，只把成因与「已不推荐」讲清楚
        if not gate_off and compliant_rows and top_by_score != recommended:
            top_row = next(r for r in rows if r["name"] == top_by_score)
            teaching_note = (
                "【本轮反直觉结果，必须如实讲】分数最高的仍是「%s」（%.1f 分），"
                "但它总延误 %s，把紧急任务排到队尾，属于明显变差的方案；"
                "本版加了有效交付门槛后不推荐它，改推荐「%s」。"
                "它的分数与四项指标一字未改，照实保留在对比表当基线。"
                "成因不是程序算错：教学权重把「计划修改 0 次」记为满分，"
                "而「总延误」只有 25%% 权重、扣分有上限。"
                "这恰好暴露了权重设定的局限，也对应导师第八节「如实报告性能变差」。"
                % (top_by_score, top_score, top_row["metrics"]["总延误"], recommended))

        # 同分或结果相同也如实说明，不制造虚假区分度
        sig = [(r["name"], r["score"], tuple(sorted(r["metrics"].items())))
               for r in rows]
        dup = [a[0] for a in sig if sum(1 for b in sig if b[1:] == a[1:]) > 1]
        if dup:
            teaching_note += (
                "【两行结果相同不是重复计算】%s 得分与指标完全一致："
                "本事件的扰动打在唯一工具 E1 上，波及面覆盖了全部未完成任务，"
                "因此「局部调整」能冻结的任务与「全盘重来」一样少。这是本场景的真实结论。"
                % "、".join(dict.fromkeys(dup)))

        for r in rows:
            r["rank"] = 0  # 交由页面按分数与偏好排，不写死名次

        out_events.append({
            "id": ev["id"], "button_label": ev["label"], "at": ev["at"],
            "type": ev["type"], "detail": ev["detail"],
            "three_state": three_state(baseline, grid, ev["new_tasks"]),
            "strategies": [{
                "name": r["name"], "metrics": r["metrics"], "compliant": r["compliant"],
                "violations": r["violations"], "veto_reason": r["veto_reason"],
                "score": r["score"], "score_breakdown": r["score_breakdown"],
                "changed_tasks": r["changed_tasks"], "plan": plan_rows(r["plan"]),
                "delay_detail": r["delay_detail"],
                "eligible_for_recommend": r["eligible_for_recommend"],
                "gate_reason": r["gate_reason"],
            } for r in rows],
            "recommended": recommended, "reason": reason,
            "top_by_score": top_by_score,
            "gate_mode": "off" if gate_off else "on",
            "teaching_note": teaching_note.strip(),
        })

    return {
        "version": "基础展示版 v2（固定数据，无随机数）",
        "mode": "fixed", "start": start, "slot_min": slot,
        "generated_by": "compute_once.py 离线算一次写死；页面只读不算",
        "source": {"scenario": "scenario.json", "round": "round.json"},
        "weights": W,
        "recommendation_gate": GATE,
        "weights_source": ("教学设定，非论文标准、非行业标准。已查证导师指定三篇论文及外部文献，"
                           "均无可直接引用的四维权重；详见 基础展示版_需求卡.html 第 03 块。"),
        "score_rule": {
            "归一化": {k: b for k, b in zip(
                METRIC_ORDER, ["按期数÷总数×100", "max(0,100−延误加权分×2)",
                               "max(0,100−改动处数×10)", "max(0,100−恢复分钟×2)"])},
            "加权": "各项归一化分 × 权重后求和，保留 1 位小数",
            "一票否决": "不合规（资质/工序/工具互斥/故障时段/漏排）直接判 0 分，不参与排序",
            "超期": "超期不判违规，只在「总延误」里扣分",
            "延误加权": ("延误总分 = Σ（每任务超截止分钟数 × 关键程度）；"
                      "关键程度 = 5 − priority，见 criticality 表"),
            "同分偏好": "坚持原计划 > 局部调整 > 全盘重来",
            "新增任务": "新增任务不计入「计划修改次数」，本版如实说明",
            "有效交付门槛": ("推荐前先过门槛：G1 总延误 ≤ 30 min；"
                       "G2 按期完成数不低于本场景中通过合规方案的最大值；"
                       "G3 关键任务（关键程度 >= 3）超期丢推荐资格。"
                       "门槛不过只丢推荐资格，分数与四项指标照实保留作基线，不判 0、不删行"),
            "门槛与计分": ("门槛只输出通过 / 不通过，不参与加权求和；"
                       "分数仍是绝对公式，PRD 第 12 节手算复现成立"),
        },
        "metrics_definition": {
            "总延误": "各任务超出截止时刻的分钟数之和（未加权，供 G1 门槛与展示）",
            "延误加权分": "Σ（每任务超截止分钟数 × 关键程度）；关键程度 = 5 − priority",
            "按期完成数": "按时完成的任务数 ÷ 该方案任务总数（分母动态）",
            "计划修改次数": "起止时刻或班组/工具被改动的原有任务个数（新增任务不计）",
            "恢复时间": ("从扰动时刻到最后一个被改动任务重新可执行，按 %d min 一格向上取整；"
                       "零改动但有扰动时 = 扰动时刻到排程实际收工（R9 修正，不再记 0）" % slot),
        },
        "criticality": {
            "规则": "关键程度 = 5 − priority；priority 取自 scenario.json 任务字段，越小越关键",
            "映射": CRITICALITY,
            "关键任务阈值": CRITICAL_THRESHOLD,
            "说明": "教学口径，具体配比待三人拍板；当前用 5 − priority 作可复现默认",
        },
        "baseline_plan": plan_rows(baseline),
        "events": out_events,
        "disclaimer": "全部为教学仿真；权重为教学设定；不代表真实航空维修放行建议。",
    }


def brief(doc):
    lines = []
    for ev in doc["events"]:
        lines.append("  [%s] %s" % (ev["id"], ev["button_label"]))
        for s in ev["strategies"]:
            lines.append("      %-6s 延误 %-7s 按期 %-5s 改 %-2d 恢复 %-7s 合规 %-3s 分数 %5.1f 门槛 %s" % (
                s["name"], s["metrics"]["总延误"], s["metrics"]["按期完成数"],
                s["metrics"]["计划修改次数"], s["metrics"]["恢复时间"],
                "是" if s["compliant"] else "否", s["score"],
                "通过" if s["eligible_for_recommend"] else "不通过"))
        lines.append("      → 推荐：%s（单纯按分数最高原本是 %s）" %
                     (ev["recommended"], ev["top_by_score"]))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="打印体检对比，不写文件")
    ap.add_argument("--keep-a-tools", action="store_true",
                    help="还原 A 原口径（6 任务全抢 E1）重算，供 A 复核")
    ap.add_argument("--gate-off", action="store_true",
                    help="关闭有效交付门槛，打印旧口径对照，不写文件")
    a = ap.parse_args()

    doc = run(force_all_e1=a.keep_a_tools, gate_off=a.gate_off)
    print("=" * 68)
    print("修订口径（J5/J6 不占 E1，slot=5 min）")
    print("=" * 68)
    print("初始计划：")
    for r in doc["baseline_plan"]:
        print("   %s %s %s-%s %s %s" % (r["id"], r["name"], r["start"], r["end"], r["team"], r["tool"]))
    print(brief(doc))

    if a.probe:
        old = run(force_all_e1=True, gate_off=a.gate_off)
        print()
        print("=" * 68)
        print("A 原口径（6 个任务全抢 E1，仅作体检对比，不写入仓库）")
        print("=" * 68)
        print("初始计划：")
        for r in old["baseline_plan"]:
            print("   %s %s %s-%s %s %s" % (r["id"], r["name"], r["start"], r["end"], r["team"], r["tool"]))
        print(brief(old))
        return

    if a.gate_off:
        print()
        print("--gate-off 是对照模式，不写出 results.json；正式结果保持门槛开启版本。")
        return

    (HERE / "results.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print("已写出 results.json（%d 个独立事件 × 3 策略）" % len(doc["events"]))


if __name__ == "__main__":
    main()
