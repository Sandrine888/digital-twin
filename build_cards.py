# -*- coding: utf-8 -*-
"""
基础展示版｜把 results.json 里写死的结果排成两张易读卡片。

只在本地构建时运行一次。
C 的 Demo 页面不要 import、不要调用本文件。
生成出来的 HTML 是纯静态文档，里面没有任何计算逻辑、没有随机数、不联网。
"""
import json
import html
import pathlib

BASE = pathlib.Path(__file__).resolve().parent
R = json.loads((BASE / "results.json").read_text(encoding="utf-8"))
SC = json.loads((BASE / "scenario.json").read_text(encoding="utf-8"))
RD = json.loads((BASE / "round.json").read_text(encoding="utf-8"))


def e(x):
    return html.escape(str(x))


def jjoin(x):
    if isinstance(x, (list, tuple)):
        return " / ".join(e(i) for i in x)
    return e(x)


CSS = """
:root{
  --ink:#1f2937; --sub:#4b5563; --line:#e5e7eb; --bg:#f6f7f9;
  --a:#2563eb; --b:#ea580c; --c:#16a34a; --bad:#dc2626; --warn:#b45309;
  --softa:#eff6ff; --softb:#fff7ed; --softc:#f0fdf4; --softbad:#fef2f2;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:"Microsoft YaHei","PingFang SC","Hiragino Sans GB",sans-serif;
  font-size:17px;line-height:1.9;-webkit-font-smoothing:antialiased}
.wrap{max-width:980px;margin:0 auto;padding:30px 18px 90px}
.hero{background:#fff;border:2px solid var(--line);border-radius:18px;
  padding:28px 30px;margin-bottom:24px;box-shadow:0 2px 10px rgba(0,0,0,.03)}
.hero h1{font-size:30px;line-height:1.4;margin:0 0 10px}
.hero .lead{font-size:21px;font-weight:800;color:var(--b);margin:0 0 12px}
.hero p{margin:5px 0;color:var(--sub)}
.kicker{display:inline-block;font-size:14px;font-weight:800;letter-spacing:1px;
  color:#fff;background:var(--b);border-radius:999px;padding:3px 14px;margin-bottom:12px}
.kicker.a{background:var(--a)} .kicker.c{background:var(--c)}
.sec{background:#fff;border:1px solid var(--line);border-radius:16px;
  padding:24px 28px;margin:0 0 22px;box-shadow:0 2px 8px rgba(0,0,0,.025)}
.sec h2{font-size:23px;line-height:1.45;margin:0 0 16px;display:flex;align-items:center;gap:12px}
.num{flex:none;display:inline-flex;align-items:center;justify-content:center;
  width:40px;height:40px;border-radius:12px;background:var(--softb);color:var(--b);
  font-size:17px;font-weight:800;border:2px solid #fed7aa}
.sec p{margin:10px 0}
.sec ul{margin:10px 0;padding-left:22px}
.sec li{margin:7px 0}
.muted{color:var(--sub);font-size:16px}
.big3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:6px 0 4px}
.tile{border:2px solid var(--line);border-radius:14px;padding:16px 16px 14px;background:#fff}
.tile .t{font-size:19px;font-weight:800;margin-bottom:6px}
.tile .d{font-size:15.5px;color:var(--sub);line-height:1.75}
.tile.blue{border-color:#bfdbfe;background:var(--softa)} .tile.blue .t{color:var(--a)}
.tile.orange{border-color:#fed7aa;background:var(--softb)} .tile.orange .t{color:var(--b)}
.tile.green{border-color:#bbf7d0;background:var(--softc)} .tile.green .t{color:var(--c)}
table{width:100%;border-collapse:collapse;font-size:15.5px;margin:12px 0}
th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#f3f4f6;font-weight:800;white-space:nowrap}
tr:last-child td{border-bottom:none}
tr.hi td{background:var(--softb)}
.tw{overflow-x:auto}
.role{display:grid;grid-template-columns:64px 1fr;gap:0;border:2px solid var(--line);
  border-radius:14px;overflow:hidden;margin:12px 0}
.role .badge{display:flex;align-items:center;justify-content:center;
  font-size:30px;font-weight:900;color:#fff}
.role.a .badge{background:var(--a)} .role.b .badge{background:var(--b)} .role.c .badge{background:var(--c)}
.role .txt{padding:14px 18px}
.role .txt b{font-size:18px}
.role .txt div{font-size:15.5px;color:var(--sub);margin-top:3px}
.note{border-left:6px solid var(--a);background:var(--softa);padding:12px 16px;
  border-radius:0 12px 12px 0;margin:14px 0;font-size:16px}
.note.warn{border-left-color:var(--warn);background:#fffbeb}
.note.bad{border-left-color:var(--bad);background:var(--softbad)}
.note.ok{border-left-color:var(--c);background:var(--softc)}
.note b{color:var(--ink)}
details{border:2px solid #fed7aa;border-radius:14px;margin:14px 0;background:#fff;overflow:hidden}
summary{cursor:pointer;padding:14px 18px;background:var(--softb);font-size:18px;
  font-weight:800;color:#9a3412;list-style:none;user-select:none}
summary::-webkit-details-marker{display:none}
summary::before{content:"\\25B8  ";font-size:16px}
details[open] summary::before{content:"\\25BE  "}
details .inner{padding:6px 20px 18px}
details details{border-color:var(--line);margin:12px 0}
details details summary{background:#f3f4f6;color:var(--ink);font-size:16.5px}
.concl{border:2px solid #fed7aa;border-radius:18px;padding:22px 26px;margin:0 0 20px;background:var(--softb)}
.concl .ev{font-size:17px;color:var(--sub);margin:0 0 8px}
.concl .pick{font-size:30px;font-weight:900;color:var(--b);line-height:1.35;margin:0 0 4px}
.concl .score{font-size:22px;font-weight:800;margin:0 0 12px}
.concl .score span{display:inline-block;background:var(--b);color:#fff;
  border-radius:10px;padding:2px 14px;font-size:24px}
.concl .why{font-size:16px;color:var(--sub);margin:0}
.pill{display:inline-block;font-size:14px;font-weight:800;border-radius:999px;
  padding:2px 12px;margin:0 6px 6px 0}
.pill.ok{background:#dcfce7;color:#15803d} .pill.bad{background:#fee2e2;color:var(--bad)}
.pill.grey{background:#f3f4f6;color:var(--sub)}
.chk{list-style:none;padding:0;margin:10px 0}
.chk li{padding:7px 0 7px 34px;position:relative;border-bottom:1px dashed var(--line)}
.chk li::before{content:"\\2610";position:absolute;left:4px;top:5px;font-size:22px;color:var(--b)}
.foot{color:var(--sub);font-size:15px;text-align:center;padding:20px 10px;line-height:1.8}
code{background:#f3f4f6;border-radius:6px;padding:1px 7px;font-size:15px;
  font-family:Consolas,Monaco,monospace}
@media(max-width:680px){
  .big3{grid-template-columns:1fr}
  .hero h1{font-size:25px}
  .sec{padding:18px 16px}
  .wrap{padding:18px 12px 60px}
}
"""


def page(title, kicker, kicker_cls, lead, hero_lines, body):
    head = (
        '<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<title>' + e(title) + '</title>\n<style>' + CSS + '</style>\n</head>\n<body>\n<div class="wrap">\n'
        '<div class="hero"><span class="kicker ' + kicker_cls + '">' + e(kicker) + '</span>'
        '<h1>' + e(title) + '</h1><p class="lead">' + lead + '</p>'
        + "".join("<p>" + x + "</p>" for x in hero_lines) + '</div>\n'
    )
    tail = (
        '<div class="foot">基础展示版 v2 · 固定数据、无随机数、页面只读不算<br>'
        + e(R["disclaimer"]) + '</div>\n</div>\n</body>\n</html>\n'
    )
    return head + body + tail


def sec(num, title, inner):
    return ('<section class="sec"><h2><span class="num">' + num + '</span>' + e(title)
            + '</h2>' + inner + '</section>\n')


def table(headers, rows, hi_rows=()):
    out = ['<div class="tw"><table><thead><tr>']
    out += ["<th>" + e(h) + "</th>" for h in headers]
    out.append("</tr></thead><tbody>")
    for i, row in enumerate(rows):
        cls = ' class="hi"' if i in hi_rows else ''
        out.append("<tr" + cls + ">")
        out += ["<td>" + c + "</td>" for c in row]
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def detail(summary, inner):
    return ("<details><summary>" + e(summary) + "</summary><div class=\"inner\">"
            + inner + "</div></details>")


# ---------------------------------------------------------------- 需求卡

def build_req():
    b = []

    b.append(sec("01", "这一版是什么", (
        '<div class="big3">'
        '<div class="tile blue"><div class="t">固定</div><div class="d">没有随机数。<br>不抽签、没有随机种子。</div></div>'
        '<div class="tile orange"><div class="t">只读</div><div class="d">数字离线算一次写死。<br>页面不现场求解。</div></div>'
        '<div class="tile green"><div class="t">展示</div><div class="d">只给导师看结论。<br>不做完整系统。</div></div>'
        '</div>'
        '<div class="note"><b>一句话：</b>从「能算」退回到「能看」。'
        '所有数据按 A 给的来，B 算一遍写死，C 以后把页面画出来。</div>'
        + table(["这一版要做", "这一版不做"], [
            ["展示 2 个固定事件", "随机抽事件"],
            ["每个事件给 3 个策略的结果", "现场重新排程 / 求解器"],
            ["4 个韧性指标 + 1 套分数", "两套权重、两套分数对比"],
            ["1 个推荐方案 + 分数展开", "显示随机种子、扰动池、run_log"],
            ["A 的数据口径核对与最小修订", "改动 A 的事件时间或任务参数"],
            ["B 的结果文档（本卡 + 结果卡）", "C 的完整 Demo 页面"],
        ])
    )))

    b.append(sec("02", "三个人各干什么", (
        '<div class="role a"><div class="badge">A</div><div class="txt"><b>出题、给数据 · 已完成</b>'
        '<div>给场景、6 个任务、班组与工具、C1–C5 约束、2 个固定事件参数。</div>'
        '<div>文件：<code>scenario.json</code> <code>round.json</code></div>'
        '<div>随机种子、扰动池、随机数生成脚本已整体归档到 <code>archive/随机版资产/</code>。</div></div></div>'
        '<div class="role b"><div class="badge">B</div><div class="txt"><b>算、比、选 · 本轮交付</b>'
        '<div>校验 C1–C5 → EDF 排队 → 三策略重排 → 四指标 → 加权评分 → 有效交付门槛 → 选推荐方案。</div>'
        '<div>文件：<code>compute_once.py</code> → <code>results.json</code> → 本卡 + <code>B结果交付卡.html</code></div>'
        '<div>离线算一次，数字全部写死。页面不调用任何 .py。</div></div></div>'
        '<div class="role c"><div class="badge">C</div><div class="txt"><b>触发与刷新、页面、状态记账 · 留给 C</b>'
        '<div>完整页面、两个按钮、三态面板、三策略对比表、对比甘特图、详细数据展开。</div>'
        '<div>本轮一行不写，见第 07 块。</div></div></div>'
        '<div class="note bad"><b>最容易混的一句：</b>更新状态 ≠ 更新计划。<br>'
        '「把已发生的事记下来」是 <b>更新状态</b>，归 C。<br>'
        '「重新算出几点到几点」是 <b>更新计划</b>，归 B（本轮已算完写死）。<br>'
        '<b>判据：</b>这一步要不要「算、比、选」？要 → B；只要「记下来或画出来」 → C。</div>'
    )))

    b.append(sec("03", "权重：查证结论（只留一套分数）", (
        '<p><b>先说结果：</b>没有查到可以直接引用的「韧性四维权重」。'
        '按约定沿用默认权重，并且只留一套分数。</p>'
        + table(["查了什么", "看到什么", "能不能用"], [
            ["导师指定的三篇论文", "没有与本四维指标对应的权重表", "不能"],
            ["Zhang / Tao / Nee 2021", "有 θ 表示效率与稳定性的权衡，案例里给 α=0.2", "不能：是两维权衡系数"],
            ["Mavraidi 2025", "有 ξ1=0.7、ξ2=0.3 的成本权重", "不能：是成本权重"],
            ["外部同类文献", "专家打分 / AHP / 熵权法 / 主观先验 / 敏感性分析", "不能：无通用标准"],
        ])
        + '<div class="note ok"><b>本版定死：</b>按期完成数 30% · 总延误 25% · '
          '计划修改次数 25% · 恢复时间 20%。<br>'
          '标注为<b>教学设定</b>，非论文标准、非行业标准。不做文献伪引用，也不做多套权重对比。</div>'
        + '<p class="muted">四个指标分别是：按期完成数、总延误、计划修改次数、恢复时间。'
          '「只留一套分数」= 每个策略只有一个总分；点开能看到这总分的 4 行组成，不是第二套分数。</p>'
    )))

    rev = SC["revision_log"]
    rows = []
    for r in rev:
        rows.append(["<b>" + e(r["编号"]) + "</b>", e(r["字段"]),
                     jjoin(r["原值"]) + " <b>→</b> " + jjoin(r["新值"]), e(r["理由"])])
    rows.append(["<b>R5</b>", "round.json 的 note / mode / events_are_independent",
                 "两个事件叠加一轮 <b>→</b> 两个事件各自独立",
                 "A 原文把 2 个事件当同一轮叠加；用户已确认是「两个独立按钮，各给一套方案」。"
                 "只改说明，事件的时间与参数一字未动。"])
    b.append(sec("04", "A 的数据体检 + 最小修订", (
        '<div class="note ok"><b>先说通过的：</b>6 个任务字段齐全；C1–C5 可判定、可写检查；'
        '两个事件参数完整（J7 的工时/截止/工具/资质齐全，E1 停用 30 min 明确）；'
        '所有 deadline 都在同一上午时间窗；工具与班组的资质清单能对上任务。</div>'
        + '<p><b>体检发现的问题与逐条补法（R1–R8）：</b></p>'
        + table(["编号", "字段", "原值 → 新值", "为什么改"], rows)
        + '<div class="note warn"><b>另外 2 个发现，不是 A 的错：</b><br>'
          '① A 原文件里带着随机种子、扰动池和随机数生成脚本。'
          '这些是后续随机版的资产，<b>不删</b>，但本轮已整体搬到 <code>archive/随机版资产/</code>。'
          '主目录现在一个随机资产都不留；A 上传的原始文件在归档区完整备份，随时可取回。<br>'
          '② A 没给初始计划、三策略结果、四指标、分数、推荐方案。'
          '这些本来就是 <b>B 的活</b>，不是数据缺陷，B 已算好写进 <code>results.json</code>。</div>'
        + '<div class="note"><b>底线：</b>A 的 2 个事件（08:30 插入 J7、09:10 E1 停用 30 min）'
          '和 6 个任务的工时、截止、前置关系，<b>一个数字都没改</b>。'
          '改动只有时间粒度、2 个「不占工位」的标记，以及口径声明。</div>'
    )))

    ev_lines = []
    for ev in R["events"]:
        pick = next(s for s in ev["strategies"] if s["name"] == ev["recommended"])
        ev_lines.append(
            '<div class="tile orange" style="margin:10px 0"><div class="t">'
            + e(ev["button_label"]) + '</div><div class="d">推荐：<b>' + e(ev["recommended"])
            + '</b> · ' + str(pick["score"]) + ' 分<br>' + e(ev["reason"]) + '</div></div>')
    b.append(sec("05", "B 算出来的固定结果", (
        '<p>两个事件<b>互相独立</b>，各自给一套方案，不叠加。详细数字看'
        ' <code>B结果交付卡.html</code>。</p>'
        + "".join(ev_lines)
        + '<div class="note warn"><b>必须如实讲的一句（R9 已修正）：</b>'
          'R9 之前 E1 场景「分数最高」的曾是「坚持原计划」70.7 分——它延误 50 min、'
          '把紧急任务排到队尾，其实是明显变差的方案，全靠「恢复时间把零改动记满分」白拿分。'
          'R9 起：①延误改为逐任务超截止 × 关键程度加权；②恢复时间不再把零改动记满分；'
          '③新增 G3「关键任务超期丢推荐资格」。修正后分数榜第一名与推荐结论自动对齐，'
          'E1、E2 都推荐「局部调整」，不再出现「分数最高却没被推荐」的反直觉现象。'
          '对应导师第八节「如实报告性能变差」，不美化数字。</div>'
        + '<div class="note"><b>门槛只判资格、不改分数：</b>'
          + e(R["score_rule"]["有效交付门槛"]) + '<br>'
          + e(R["score_rule"]["门槛与计分"]) + '<br>'
          '配置写在 <code>compute_once.py</code> 的 <code>GATE</code> 常量里，'
          '并原样输出到 <code>results.json</code> 供 C 读取；A 的 <code>scenario.json</code> 一字未动。</div>'
    )))

    b.append(sec("06", "文件清单 / 数据接口", (
        table(["文件", "谁给", "本版怎么用"], [
            ["<code>scenario.json</code>", "A（B 最小修订）", "场景与约束；fixed_mode=true；含 R1–R7 修订日志"],
            ["<code>round.json</code>", "A（B 修订说明）", "2 个固定事件；mode=fixed；含 R5、R8 修订日志"],
            ["<code>A数据一页速览.html</code>", "B", "A 数据的易读速览（7 块），给 A 复核、C 了解数据结构"],
            ["<code>A数据一页速览.pdf</code>", "B", "上面那张卡的 PDF 打印版，可直接发给 A"],
            ["<code>archive/随机版资产/</code>", "A 的原始资产", "<b>归档区，本版完全不用</b>；后续随机版从这里取回"],
            ["<code>compute_once.py</code>", "B", "离线算一次。<b>页面不 import</b>"],
            ["<code>results.json</code>", "B", "<b>C 的页面唯一要读的文件</b>；含 <code>eligible_for_recommend</code> / <code>gate_reason</code> / <code>top_by_score</code>"],
            ["<code>build_cards.py</code>", "B", "构建时把结果排成两张卡片，只跑一次"],
            ["<code>基础展示版_需求卡.html</code>", "B", "本文档"],
            ["<code>B结果交付卡.html</code>", "B", "结果文档（非 Demo 页面）"],
            ["<code>README.md</code>", "仓库", "文件结构说明"],
        ])
        + '<div class="note"><b>C 只需要做一件事：</b>读 <code>results.json</code>，把里面的数据画出来。'
          '不需要跑 Python、不需要联网、不需要数据库、不需要求解器、不需要装包。</div>'
    )))

    cjobs = [
        "做完整的 HTML 展示页面（本轮不写）。",
        "放两个固定按钮：08:30 插入紧急任务 J7 / 09:10 工具 E1 失效 30 min。",
        "点一个按钮，只显示那一个事件的方案；两个事件互不叠加。",
        "做触发与刷新：按钮 → 页面切到对应事件的结论。",
        "做三态面板：已完成 / 正在执行 / 尚未开始（读 <code>three_state</code>）。",
        "做三策略对比表（读 <code>strategies</code>）。",
        "对比表加一列「推荐资格 / 理由」（读 <code>eligible_for_recommend</code> / <code>gate_reason</code>）。",
        "首屏取 <code>recommended</code>，不要自己按分数高低选；分数最高的基线方案照实保留（读 <code>top_by_score</code>）。",
        "做对比甘特图（读 <code>baseline_plan</code> 与每个策略的 <code>plan</code>）。",
        "做「详细数据」与「分数组成」的展开（读 <code>score_breakdown</code>）。",
        "做状态记账：只记已经发生的事实，不重新算计划。",
        "页面里不显示随机种子、不显示扰动池、不生成 run_log。",
    ]
    b.append(sec("07", "留给 C 的任务清单（本轮一行不写）", (
        '<div class="note bad"><b>这份清单是给 C 的，不是本轮成果。</b>'
        'B 这一轮只交数据、口径和两张静态卡片；下面 12 条由 C 后面实现。</div>'
        '<ul>' + "".join("<li>" + x + "</li>" for x in cjobs) + '</ul>'
        + '<div class="note"><b>边界判据再放一次：</b>要「算、比、选」→ B（已写死）；'
          '只要「记下来或画出来」→ C。</div>'
    )))

    checks = [
        "双击 HTML 就能看，不联网、不装包、不报错。",
        "两个事件各有且只有 1 个推荐方案，且都通过了有效交付门槛。",
        "分数最高的基线方案照实保留：不删行、不判 0、四项指标与分数一字未改。",
        "全篇只有 1 套权重、1 套分数。",
        "分数能点开，看到 4 行组成（归一化分 × 权重）。",
        "详细数据在结论后面，默认不挡住结论。",
        "主目录搜不到随机种子，也没有随机数。",
        "旧版算例的分数没有混进本版结果数据。",
        "随机资产已归档，A 的原始文件在归档区完整保留。",
        "C 的完整页面还没写，任务清单已经写清楚。",
        "GitHub 仓库里文件齐全，A 能直接复核修订。",
    ]
    b.append(sec("08", "验收清单（怎么算做完）", (
        '<ul class="chk">' + "".join("<li>" + e(x) + "</li>" for x in checks) + '</ul>'
    )))

    b.append(sec("09", "作废清单（数字一律不要再用）", (
        '<ul>'
        '<li>成果汇报包第 3 节手绘图里的数字。</li>'
        '<li>成果汇报包第 7 节策略表里的数字。</li>'
        '<li>旧的 84.0 / 86.5 分数算例（那是 4 任务的旧口径）。</li>'
        '<li>接口速查卡里「A 写 validate.py」的旧分工：A 不写规则，校验全在 B。</li>'
        '<li>PRD v0.3 的随机版流程：<b>文件保留不删</b>，只标为后续随机版路线图，本版不照它执行。</li>'
        '</ul>'
        '<div class="note warn"><b>原因：</b>A 仓库里的数据是 PRD v0.2 随机版口径，'
        '和 PRD v0.3、成果包第 3/7 节不是同一套数据。'
        '本版以 A 的仓库数据为唯一输入，两套数字绝不能混用。</div>'
    )))

    return page(
        "基础展示版 · 需求卡", "B 的交付说明", "",
        "这一版只用来「看」，不用来「算」。",
        ["所有数据按 A 给的来。B 离线算一次写死。没有随机数。",
         "本卡说明：需求、口径、A 数据改了什么、C 后面要做什么。",
         "<span class=\"muted\">配套阅读：<code>B结果交付卡.html</code>（结论 + 详细数据）</span>"],
        "".join(b))


# ---------------------------------------------------------------- 结果卡

MORDER = ["按期完成数", "总延误", "计划修改次数", "恢复时间"]


def metric_cells(s):
    m = s["metrics"]
    return [e(m.get(k, "")) for k in MORDER]


def plan_table(plan):
    rows = []
    for p in plan:
        over = p.get("超期", 0)
        over_txt = ("<b style='color:var(--bad)'>超 " + e(over) + " min</b>"
                    if over else "<span class='pill ok'>按期</span>")
        rows.append(["<b>" + e(p["id"]) + "</b>", e(p["name"]), e(p["start"]), e(p["end"]),
                     e(p["team"]), e(p["tool"]), e(p["deadline"]), over_txt])
    return table(["任务", "内容", "开始", "结束", "班组", "工具", "截止", "结果"], rows)


def breakdown_table(s):
    rows = []
    for bd in s["score_breakdown"]:
        rows.append([e(bd["指标"]), jjoin(bd.get("原始值", "")), e(bd["归一化分"]),
                     e(bd["权重"]), "<b>" + e(bd["加权得分"]) + "</b>"])
    rows.append(["<b>总分</b>", "—", "—", "—",
                 "<b style='color:var(--b);font-size:18px'>" + e(s["score"]) + "</b>"])
    return (table(["指标", "原始值", "归一化分", "× 权重", "= 加权得分"], rows, hi_rows=(len(rows) - 1,))
            + '<p class="muted">' + e(R["score_rule"]["加权"]) + '。'
            '归一化公式：' + e(R["score_rule"]["归一化"]["按期完成数"]) + '；'
            + e(R["score_rule"]["归一化"]["总延误"]) + '；'
            + e(R["score_rule"]["归一化"]["计划修改次数"]) + '；'
            + e(R["score_rule"]["归一化"]["恢复时间"]) + '。</p>')


def three_state_table(ev):
    rows = []
    for r in ev["three_state"]:
        pill = {"已完成": "ok", "正在执行": "grey", "尚未开始": "grey"}.get(r["state"], "grey")
        rows.append(["<b>" + e(r["id"]) + "</b>", e(r["name"]),
                     e(r["start"]) + " ~ " + e(r["end"]),
                     "<span class='pill " + pill + "'>" + e(r["state"]) + "</span>",
                     e(r.get("note", ""))])
    return table(["任务", "内容", "原计划时段", "状态", "说明"], rows)


def strategy_compare(ev):
    rows = []
    for i, s in enumerate(ev["strategies"]):
        ok = ("<span class='pill ok'>合规</span>" if s["compliant"]
              else "<span class='pill bad'>不合规 · 一票否决</span>")
        gate = ("<span class='pill ok'>可推荐</span>" if s["eligible_for_recommend"]
                else "<span class='pill bad'>不推荐</span>")
        rows.append(["<b>" + e(s["name"]) + "</b>"] + metric_cells(s)
                    + ["<b style='font-size:18px'>" + e(s["score"]) + "</b>", ok,
                       gate + "<br><span class='muted'>" + e(s["gate_reason"]) + "</span>"])
    hi = tuple(i for i, s in enumerate(ev["strategies"]) if s["name"] == ev["recommended"])
    out = table(["策略"] + MORDER + ["分数", "合规", "推荐资格 / 理由"], rows, hi_rows=hi)
    for s in ev["strategies"]:
        if not s["compliant"]:
            out += ('<div class="note bad"><b>' + e(s["name"]) + ' 被一票否决：</b>'
                    + e(s["veto_reason"]) + '</div>')
    return out


def event_detail(ev):
    inner = []
    inner.append(detail("① 三策略对比（四指标 + 分数 + 合规）", strategy_compare(ev)))
    inner.append(detail("② 分数怎么算出来的（每个策略 4 行）",
                        "".join("<h3 style='font-size:18px;margin:16px 0 4px'>"
                                + e(s["name"]) + " · " + e(s["score"]) + " 分</h3>"
                                + breakdown_table(s) for s in ev["strategies"])))
    inner.append(detail("③ 三态面板（扰动发生那一刻）", three_state_table(ev)))
    inner.append(detail("④ 每个策略的详细排程表",
                        "".join(detail(e(s["name"]) + " · 改动任务："
                                       + (", ".join(s["changed_tasks"]) if s["changed_tasks"] else "无"),
                                       plan_table(s["plan"]))
                                for s in ev["strategies"])))
    return "".join(inner)


def build_result():
    b = []
    concl = []
    for ev in R["events"]:
        pick = next(s for s in ev["strategies"] if s["name"] == ev["recommended"])
        m = pick["metrics"]
        pills = "".join("<span class='pill grey'>" + e(k) + "：" + e(m.get(k, "")) + "</span>"
                        for k in MORDER)
        gap = ("<p class='why'><b>分数最高的另有其人：</b>"
               + e(ev["top_by_score"])
               + "（未过有效交付门槛，已照实保留作基线，不推荐）</p>"
               if ev.get("top_by_score") and ev["top_by_score"] != ev["recommended"] else "")
        concl.append(
            '<div class="concl"><p class="ev">固定事件 ' + e(ev["id"]) + ' · ' + e(ev["button_label"])
            + '</p><p class="pick">推荐 → ' + e(ev["recommended"])
            + '</p><p class="score">分数 <span>' + e(pick["score"]) + '</span></p>'
            + '<p>' + pills + '</p>' + gap
            + '<p class="why">' + e(ev["reason"]) + '</p></div>')
        if ev.get("teaching_note"):
            concl.append('<div class="note warn"><b>反直觉，必须如实讲：</b><br>'
                         + e(ev["teaching_note"]) + '</div>')
    b.append('<section class="sec" style="padding-top:8px"><h2><span class="num">A</span>'
             '先看结论（两套方案，互不叠加）</h2>' + "".join(concl) + '</section>\n')

    b.append('<div class="note" style="font-size:18px"><b>下面是详细数据。</b>'
             '默认收起来，不挡住结论。想看哪一块，点开哪一块。</div>')

    b.append(sec("B", "详细数据（点开看）", (
        detail("评分口径：权重、公式、一票否决", (
            table(["指标", "权重", "定义"], [
                ["<b>" + e(k) + "</b>", "<b>" + e(R["weights"][k]) + "</b>",
                 e(R["metrics_definition"][k])] for k in MORDER])
            + '<div class="note"><b>一票否决：</b>' + e(R["score_rule"]["一票否决"]) + '<br>'
              '<b>超期：</b>' + e(R["score_rule"]["超期"]) + '<br>'
              '<b>同分偏好：</b>' + e(R["score_rule"]["同分偏好"]) + '<br>'
              '<b>新增任务：</b>' + e(R["score_rule"]["新增任务"]) + '<br>'
              '<b>有效交付门槛：</b>' + e(R["score_rule"]["有效交付门槛"]) + '<br>'
              '<b>门槛与计分：</b>' + e(R["score_rule"]["门槛与计分"]) + '</div>'
            + '<div class="note ok"><b>推荐门槛配置（教学设定，三人拍板后可改）：</b><br>'
              'G1：' + e(R["recommendation_gate"]["G1"]["metric"]) + ' '
              + e(R["recommendation_gate"]["G1"]["op"]) + ' '
              + e(R["recommendation_gate"]["G1"]["budget_min"]) + ' min（唯一主门槛）<br>'
              'G2：' + e(R["recommendation_gate"]["G2"]["op"]) + '（可选加固）<br>'
              '已删除：' + e(R["recommendation_gate"]["deleted_rule"]) + '<br>'
              '用法：' + e(R["recommendation_gate"]["policy_note"]) + '</div>'
            + '<div class="note warn"><b>权重来源：</b>' + e(R["weights_source"]) + '</div>'
        ))
        + detail("初始计划（静态数据，B 不每次重算）", (
            '<p class="muted">开始 ' + e(R["start"]) + ' · 时间格 ' + e(R["slot_min"])
            + ' min · 排队规则 EDF（按截止从早到晚）</p>' + plan_table(R["baseline_plan"])
        ))
        + "".join(detail("事件 " + e(ev["id"]) + "：" + e(ev["button_label"]) + " 的全部数据",
                         event_detail(ev)) for ev in R["events"])
        + detail("数据来源、口径与免责", (
            '<ul><li>输入：<code>' + e(R["source"]["scenario"]) + '</code> + <code>'
            + e(R["source"]["round"]) + '</code></li>'
            '<li>结果：<code>' + e(R["generated_by"]) + '</code></li>'
            '<li>模式：<code>' + e(R["mode"]) + '</code>（固定、无随机数）</li>'
            '<li>推荐资格字段：每个策略的 <code>eligible_for_recommend</code> / '
            '<code>gate_reason</code>；事件级 <code>recommended</code> / '
            '<code>top_by_score</code>。C 的页面读这些字段即可，不要自己按分数选。</li>'
            '<li>约束：全按 A 的 C1–C5；工具故障时段内不得占用 E1。</li>'
            '<li>分母动态：插入 J7 的场景按 7 个任务算，工具失效场景按 6 个任务算。</li>'
            '<li>免责：' + e(R["disclaimer"]) + '</li></ul>'
        ))
    )))

    b.append('<div class="note bad"><b>这份不是 C 的 Demo 页面。</b>'
             '它是 B 的结果文档：没有两个紧急事件按钮、没有触发刷新、没有动态甘特图、没有状态记账。'
             '那些都留给 C，清单写在 <code>基础展示版_需求卡.html</code> 第 07 块。</div>')

    return page(
        "B 的结果交付卡", "B 的结果", "a",
        "一套分数，写死，页面只读。",
        ["两个固定事件，各自一套三策略结果和一个推荐方案。",
         "推荐前先过「有效交付门槛」；分数最高的基线方案照实保留，不删、不改分。",
         "结论先在最上面。详细数据在后面，点开才展开。",
         "<span class=\"muted\">数据来源：<code>results.json</code> · 无随机数 · 不联网</span>"],
        "".join(b))


def main():
    p1 = BASE / "基础展示版_需求卡.html"
    p2 = BASE / "B结果交付卡.html"
    p1.write_text(build_req(), encoding="utf-8")
    p2.write_text(build_result(), encoding="utf-8")
    print("已生成:", p1.name, p1.stat().st_size, "bytes")
    print("已生成:", p2.name, p2.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
