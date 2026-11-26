# -*- coding: utf-8 -*-
# 【基础展示版说明】本文件在基础展示版中不运行。
# 本版完全固定、无随机数；此文件仅为后续随机版保留。C 的页面不要 import 它。
"""
generator.py —— A 的随机数生成器（PRD v0.2）
职责只有一件：固定 seed，从 scenario.json 的扰动池抽 2 个事件，
随机生成每个事件的任务详情和出现时间，写入 round.json。

明确不做：不排程、不重排、不校验违规、不算分。那些都是 B 的活。
"""

import json
import random
from pathlib import Path

BASE = Path(__file__).resolve().parent
SCENARIO = BASE / "scenario.json"
ROUND = BASE / "round.json"


def load_scenario():
    with open(SCENARIO, "r", encoding="utf-8") as f:
        return json.load(f)


def to_clock(start, minutes_after):
    """把 '08:00' 加上 N 分钟，转成 '08:40' 这样的字符串。"""
    hour, minute = map(int, start.split(":"))
    total = hour * 60 + minute + minutes_after
    return f"{total // 60:02d}:{total % 60:02d}"


def make_insert_task(rng, cfg, start):
    """事件类型一：紧急任务插入，生成带完整 10 字段的任务。"""
    opt = cfg["options"]
    at_min = rng.choice(opt["at_min"])
    duration = rng.choice(opt["duration"])
    qualification = rng.choice(opt["qualification"])
    deadline_gap = rng.choice(opt["deadline_gap"])
    return {
        "at": to_clock(start, at_min),
        "type": "insert_task",
        "task": {
            "id": "J7",
            "plane": rng.choice(opt["plane"]),
            "name": "紧急插入任务",
            "duration": duration,
            "earliest": to_clock(start, at_min),
            "deadline": to_clock(start, at_min + deadline_gap),
            "tool": "E1",
            "qualification": qualification,
            "priority": rng.choice(opt["priority"]),
            "predecessor": [],
        },
    }


def make_tool_failure(rng, cfg, start):
    """事件类型二：工具临时失效。"""
    opt = cfg["options"]
    at_min = rng.choice(opt["at_min"])
    return {
        "at": to_clock(start, at_min),
        "type": "tool_failure",
        "tool": rng.choice(opt["tool"]),
        "minutes": rng.choice(opt["minutes"]),
    }


BUILDERS = {
    "insert_task": make_insert_task,
    "tool_failure": make_tool_failure,
}


def main():
    scenario = load_scenario()
    seed = scenario["seed"]
    start = scenario["start"]
    rng = random.Random(seed)

    # 只从 enabled=true 的扰动类型里抽，保证本月只启用前两类
    enabled = [c for c in scenario["event_pool"] if c.get("enabled")]
    if len(enabled) < 2:
        raise ValueError("启用的扰动类型不足 2 类，无法抽签")

    picked = rng.sample(enabled, 2)
    drawn = []
    for cfg in picked:
        build = BUILDERS.get(cfg["type"])
        if build is None:
            raise ValueError(f"generator.py 尚未实现该启用类型：{cfg['type']}")
        drawn.append(build(rng, cfg, start))

    # 按出现时间排序，方便三策略共用同一时间线
    drawn.sort(key=lambda e: e["at"])

    round_data = {
        "seed": seed,
        "drawn_events": drawn,
        "note": "本轮抽中的 2 个事件；三个策略必须共用这一份 round.json",
    }
    with open(ROUND, "w", encoding="utf-8") as f:
        json.dump(round_data, f, ensure_ascii=False, indent=2)

    print(f"seed = {seed}")
    print(f"已生成 {ROUND.name}，抽中 {len(drawn)} 个事件：")
    for e in drawn:
        print(f"  {e['at']}  {e['type']}")


if __name__ == "__main__":
    main()
