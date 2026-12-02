'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = value => Number(value).toFixed(1);
  const storageKey = 'mro-advanced-runs-v1';
  let data = null, selected = null, busy = false, detailOpen = false, activeMode = 'basic';
  let logs = [];
  try { const saved = JSON.parse(localStorage.getItem(storageKey) || '[]'); if (Array.isArray(saved)) logs = saved.slice(-50); } catch (_) { /* 存储不可用时保留内存记录。 */ }

  function clock(minute) {
    const [h, m] = (data?.start || '08:00').split(':').map(Number);
    const total = h * 60 + m + minute;
    return `${String(Math.floor(total / 60) % 24).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}${total >= 1440 ? ' +1日' : ''}`;
  }
  function setMode(mode) {
    activeMode = mode;
    $('basic-view').hidden = mode !== 'basic';
    $('advanced-view').hidden = mode !== 'advanced';
    for (const name of ['basic', 'advanced']) {
      $(`${name}-tab`).classList.toggle('active', mode === name);
      $(`${name}-tab`).setAttribute('aria-pressed', String(mode === name));
    }
    history.replaceState(null, '', `${location.pathname}${mode === 'advanced' ? '#advanced' : '#basic'}`);
    if (mode === 'basic') fitBasic();
    else if (!data && !busy) loadRound(Number($('seed').value));
  }
  $('basic-tab').onclick = () => setMode('basic');
  $('advanced-tab').onclick = () => setMode('advanced');
  let frameObserver;
  function fitBasic() {
    const frame = $('basic-frame');
    const wrap = frame.contentDocument?.querySelector('.wrap');
    if (wrap && activeMode === 'basic') frame.style.height = `${Math.ceil(wrap.getBoundingClientRect().height + 8)}px`;
  }
  $('basic-frame').addEventListener('load', () => {
    frameObserver?.disconnect();
    const wrap = $('basic-frame').contentDocument?.querySelector('.wrap');
    if (wrap) { frameObserver = new ResizeObserver(fitBasic); frameObserver.observe(wrap); }
    fitBasic();
  });
  window.addEventListener('resize', fitBasic);

  function setBusy(value) {
    busy = value;
    $('advanced-board').setAttribute('aria-busy', String(value));
    document.querySelectorAll('[data-compute], #seed, #events button, #reset').forEach(el => { el.disabled = value; });
  }
  function fail(error) {
    $('error').textContent = error.message || String(error);
    $('error').hidden = false;
  }
  async function request(path, seed) {
    const response = await fetch(`${path}?seed=${seed}`);
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || `请求失败（${response.status}）`);
    return result;
  }
  function saveRun(run, kind = '回放') {
    logs.push({recorded_at: new Date().toISOString(), kind, ...run});
    logs = logs.slice(-50);
    try { localStorage.setItem(storageKey, JSON.stringify(logs)); } catch (_) { $('status').textContent += ' · 浏览器存储不可用，请及时导出记录。'; }
  }
  async function loadRound(seed) {
    if (busy) return;
    if (!Number.isInteger(seed) || seed < 0 || seed > 4294967295) { fail(new Error('seed 必须是 0～4294967295 的整数')); return; }
    setBusy(true); $('error').hidden = true;
    $('status').textContent = `正在计算 seed ${seed}…`;
    try {
      const result = await request('/api/round', seed);
      data = result; selected = null; detailOpen = false;
      $('seed').value = data.seed;
      renderRound();
      saveRun(data);
    } catch (error) { fail(error); $('status').textContent = data ? `当前仍显示 seed ${data.seed} 的结果。` : '载入失败，可点击回放重试。'; }
    finally { setBusy(false); }
  }
  $('seed-form').onsubmit = event => { event.preventDefault(); loadRound(Number($('seed').value)); };
  $('next').onclick = () => loadRound((data?.seed ?? Number($('seed').value)) + 1);
  $('reset').onclick = () => { selected = null; detailOpen = false; renderSelection(); };

  function rangeFor(plans, event = null) {
    return Math.ceil(Math.max(120, ...plans.flatMap(plan => plan.map(p => p.end)), event?.type === 'tool_failure' ? selected.at_min + event.minutes : 0) / 30) * 30;
  }
  function gantt(plan, {extent, event = null, changed = [], label = '资源甘特图'} = {}) {
    extent ??= rangeFor([plan]);
    const W = 780, left = 48, right = 23, rowH = 42, head = 32;
    const resources = [...data.scenario.resources.teams, ...data.scenario.resources.tools];
    const height = head + resources.length * rowH + 8;
    const x = minute => left + minute / extent * (W - left - right);
    const tickStep = extent > 240 ? 60 : 30;
    const pid = `pause-${Math.random().toString(36).slice(2)}`;
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${height}" role="img" aria-label="${escape(label)}"><title>${escape(label)}；横轴时间，纵轴班组和工具。同一任务在多行表示同时占用。</title><defs><pattern id="${pid}" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(45)"><rect width="7" height="7" fill="#f3f4f6"/><rect width="2" height="7" fill="#cbd5e1"/></pattern></defs><rect width="${W}" height="${height}" fill="white"/>`;
    for (let t = 0; t <= extent; t += tickStep) {
      svg += `<line x1="${x(t)}" y1="${head - 5}" x2="${x(t)}" y2="${height}" stroke="#f1f3f6"/><text x="${x(t)}" y="18" text-anchor="${t === extent ? 'end' : t === 0 ? 'start' : 'middle'}" fill="#9ca3af" font-size="12" font-family="Arial,sans-serif">${clock(t)}</text>`;
    }
    resources.forEach((resource, row) => {
      const y = head + row * rowH + 6;
      svg += `<text x="1" y="${y + 18}" fill="#6b7280" font-family="Arial,sans-serif" font-size="13" font-weight="700"><title>${escape(resource.name)}</title>${escape(resource.id)}</text>`;
      if (event?.type === 'tool_failure' && event.tool === resource.id) {
        svg += `<rect x="${x(selected.at_min)}" y="${y - 5}" width="${x(selected.at_min + event.minutes) - x(selected.at_min)}" height="39" fill="#fee2e2" stroke="#f87171" stroke-dasharray="3 3"><title>${escape(resource.id)} 故障 ${event.at}—${clock(selected.at_min + event.minutes)}</title></rect>`;
      }
      plan.filter(p => [...p.teams, ...p.tools].includes(resource.id)).forEach(p => {
        const late = p.end > p.deadline_min, isNew = !data.baseline_plan.some(t => t.id === p.id);
        const fill = late ? '#fee2e2' : isNew ? '#ffedd5' : resource.id.startsWith('T') ? '#d1fae5' : '#dbeafe';
        const stroke = late ? '#fca5a5' : isNew ? '#fdba74' : resource.id.startsWith('T') ? '#86efac' : '#93c5fd';
        const ink = late ? '#b91c1c' : isNew ? '#c2410c' : resource.id.startsWith('T') ? '#047857' : '#1d4ed8';
        const title = `${p.id} ${p.name}｜${clock(p.start)}—${clock(p.end)}｜工时 ${p.duration} min｜截止 ${p.deadline}｜${[...p.teams, ...p.tools].join(' + ')}${late ? '｜超期' : ''}${changed.includes(p.id) ? '｜已改动' : ''}`;
        svg += `<g><title>${escape(title)}</title>`;
        p.pauses.forEach(pause => { svg += `<rect x="${x(pause.start)}" y="${y}" width="${x(pause.end) - x(pause.start)}" height="27" fill="url(#${pid})" stroke="#9ca3af"/><text x="${(x(pause.start) + x(pause.end)) / 2}" y="${y + 18}" text-anchor="middle" font-size="10" fill="#4b5563">等待</text>`; });
        p.segments.forEach(segment => {
          const width = x(segment.end) - x(segment.start);
          svg += `<rect x="${x(segment.start)}" y="${y}" width="${width}" height="27" rx="4" fill="${fill}" stroke="${stroke}" stroke-width="${changed.includes(p.id) ? 2 : 1}"${changed.includes(p.id) ? ' stroke-dasharray="4 2"' : ''}/>`;
          if (width >= 22) svg += `<text x="${x(segment.start) + width / 2}" y="${y + 18}" fill="${ink}" text-anchor="middle" font-size="12" font-weight="700" font-family="Arial,sans-serif">${escape(p.id)}</text>`;
        });
        svg += '</g>';
      });
    });
    if (event) svg += `<line x1="${x(selected.at_min)}" y1="25" x2="${x(selected.at_min)}" y2="${height}" stroke="#ea580c" stroke-dasharray="4 4"><title>事件发生 ${escape(event.at)}</title></line>`;
    svg += '</svg>';
    return `<div class="g-scroll">${svg}</div><div class="legend"><span><i style="background:#d1fae5"></i>班组</span><span><i style="background:#dbeafe"></i>工具</span><span><i style="background:#ffedd5"></i>新增任务</span><span><i style="background:#fee2e2"></i>超期</span><span><i class="change"></i>已改动</span><span><i class="pause"></i>暂停，资源保留</span></div>`;
  }

  function renderRound() {
    $('status').textContent = `seed ${data.seed} · ${data.scenario.resources.teams.length} 个班组 / ${data.scenario.resources.tools.length} 个工具 · 两个独立事件`;
    $('baseline-end').textContent = `收工 ${clock(Math.max(...data.baseline_plan.map(p => p.end)))}`;
    $('baseline-chart').innerHTML = gantt(data.baseline_plan, {label: '初始甘特图 EDF'});
    $('events').innerHTML = data.events.map((item, i) => {
      const e = item.event;
      return `<button class="btn" data-event="${i}" aria-pressed="false"><span class="no">${i + 1}</span>${e.type === 'insert_task' ? '紧急任务插入' : '工具临时失效'}<small>${escape(item.label)}</small><small>${e.type === 'insert_task' ? `${escape(e.task.qualifications.join(' / '))} · 截止 ${escape(e.task.deadline)}` : '期间中断，恢复后续做'}</small></button>`;
    }).join('');
    $('events').querySelectorAll('button').forEach(button => { button.onclick = () => { selected = data.events[Number(button.dataset.event)]; detailOpen = false; renderSelection(); }; });
    $('source-note').textContent = `A 多资源 v0.3 · 计算步长 ${data.step_min} 分钟（保留 15 / 25 分钟工时）· 恢复指标按 ${data.recovery_slot_min} 分钟向上取整 · 场景指纹 ${data.scenario_hash.slice(0, 12)} · 基础任务与资源固定，随机改变扰动时刻和参数。`;
    $('batch-result').hidden = true;
    renderSelection();
  }
  function renderSelection() {
    $('events').querySelectorAll('button').forEach((button, i) => {
      const on = data.events[i] === selected;
      button.classList.toggle('on', on); button.setAttribute('aria-pressed', String(on));
    });
    $('result').hidden = !selected; $('detail-toggle').hidden = !selected;
    $('detail').hidden = !selected || !detailOpen;
    $('detail-toggle').setAttribute('aria-expanded', String(detailOpen));
    $('detail-toggle').innerHTML = `${detailOpen ? '收起详情' : '展示详情'} <span>${detailOpen ? '▴' : '▾'}</span>`;
    if (!selected) { $('result').innerHTML = ''; $('detail').innerHTML = ''; return; }
    const winner = selected.strategies.find(s => s.name === selected.recommended);
    const extent = rangeFor([data.baseline_plan, ...selected.strategies.map(s => s.plan)], selected.event);
    const result = $('result');
    result.className = 'result';
    result.innerHTML = `<div class="result-hd"><div><span class="eyebrow">${winner ? '推荐方案' : '推荐结果'}</span><span class="pick">${escape(winner?.name || '暂无通过门槛的方案')}</span></div>${winner ? `<div class="score">${fmt(winner.score)}<small>分</small></div>` : ''}</div><p class="why"><b>原因</b> ${escape(selected.reason)}${winner ? ` 本轮按期 ${winner.metrics.ontime}/${winner.metrics.total}，总延误 ${winner.metrics.delay} min，改动 ${winner.metrics.changes} 项，恢复 ${winner.metrics.recovery} min。` : ''}</p>`;
    if (winner) {
      result.innerHTML += `${gantt(winner.plan, {extent, event: selected.event, changed: winner.changed_tasks, label: '推荐方案 ' + winner.name})}<div class="chg">改动任务：${winner.changed_tasks.length ? winner.changed_tasks.map(id => `<span class="tag">${escape(id)}</span>`).join('') : '无'}${selected.event.type === 'insert_task' ? ' · 新增 J7 单独标记，不计入原任务改动数' : ''}</div>${scoreDetails(winner)}<button class="small-btn" data-png="recommended">导出推荐甘特图 PNG</button>`;
    } else {
      result.innerHTML += `<div class="small">${selected.strategies.map(s => `<p><b>${escape(s.name)} · ${fmt(s.score)} 分</b> · ${s.compliant ? '合规' : '一票否决'}<br>${escape(s.gate_reason)}</p>`).join('')}</div><p class="small">下方详情保留三个方案的完整排程与评分，供比较。</p>`;
    }
    $('detail').innerHTML = renderDetail(extent);
  }
  function scoreDetails(s) {
    return `<details><summary>评分组成 · 权重与归一化</summary><div class="inner"><div class="tw"><table><thead><tr><th>指标</th><th>原始值</th><th>归一化</th><th>权重</th><th>加权分</th></tr></thead><tbody>${s.score_breakdown.map(b => `<tr><td>${escape(b.metric)}</td><td>${escape(b.raw)}</td><td>${Number(b.normalized).toFixed(4)}</td><td>${Math.round(b.weight * 100)}%</td><td>${Number(b.weighted).toFixed(4)}</td></tr>`).join('')}</tbody></table></div>${s.score_breakdown.map(b => `<p>${escape(b.metric)}：${escape(b.formula)}</p>`).join('')}<p>加权分求和后四舍五入至一位小数：${fmt(s.raw_score)}。${s.compliant ? '' : '因合规一票否决，最终得分为 0。'}恢复时间按改动任务最后一次开工／恢复时刻减事件时刻；零改动时计至实际收工。</p><p>门槛：${escape(s.gate_reason)}</p><p>同分顺序：坚持原计划 → 局部调整 → 全盘重来。分数排名保留合规方案，推荐另需通过全部门槛。</p></div></details>`;
  }
  function planTable(plan) {
    return `<details><summary>任务与资源明细</summary><div class="inner tw"><table><thead><tr><th>任务</th><th>班组 / 工具</th><th>执行区间</th><th>截止</th></tr></thead><tbody>${plan.map(p => `<tr><td title="${escape(p.name)}">${escape(p.id)} · ${escape(p.name)}</td><td>${escape([...p.teams, ...p.tools].join(' / '))}</td><td>${p.segments.map(s => `${clock(s.start)}—${clock(s.end)}`).join('，')}</td><td>${escape(p.deadline)}</td></tr>`).join('')}</tbody></table></div></details>`;
  }
  function renderDetail(extent) {
    const states = ['已完成', '正在执行', '尚未开始'];
    return `<section class="sect"><h3><span class="no">1</span>事件发生时的任务状态</h3><p class="desc">${escape(selected.label)} · 事件先于同一时刻的新任务开工生效。已执行部分冻结；故障任务中断续做。</p><div class="states">${states.map(state => `<div class="state-col"><div class="sh">${state}</div>${selected.three_state.filter(t => t.state === state).map(t => `<div class="si"><b>${escape(t.id)}</b> ${escape(t.name)}<span>${escape(t.note)}</span></div>`).join('') || '<div class="si">无</div>'}</div>`).join('')}</div></section>
      <section class="sect"><h3><span class="no">2</span>三策略对比与评分</h3><p class="desc">同一事件、同一初始排程。先独立校验合规，再评分并检查推荐门槛。</p><div class="tw"><table><thead><tr><th>方案</th><th>总延误 / min</th><th>按期完成</th><th>改动数</th><th>恢复 / min</th><th>合规</th><th>分数 / 排名</th><th>推荐门槛</th></tr></thead><tbody>${selected.strategies.map(s => `<tr class="${!s.compliant ? 'veto' : s.name === selected.recommended ? 'rec' : ''}"><td><b>${escape(s.name)}</b>${s.name === selected.recommended ? ' <span class="pill rec">推荐</span>' : ''}</td><td>${s.metrics.delay}</td><td>${s.metrics.ontime}/${s.metrics.total}</td><td>${s.metrics.changes}</td><td>${s.metrics.recovery}</td><td><span class="pill ${s.compliant ? 'ok' : 'no'}">${s.compliant ? '合规' : '否决'}</span></td><td class="num">${fmt(s.score)} / ${s.rank ?? '—'}</td><td class="free">${escape(s.gate_reason)}</td></tr>`).join('')}</tbody></table></div><p class="small">G1：${escape(data.gate.G1)}；G2：${escape(data.gate.G2)}；G3：${escape(data.gate.G3)}。关键程度 = 5 − priority。</p>${selected.strategies.map(s => `<details><summary>${escape(s.name)} · ${fmt(s.score)} 分 · 评分及校验</summary><div class="inner">${scoreDetails(s)}<p>校验：${s.violations.length ? escape(s.violations.join('；')) : '未发现资源冲突、资质、前置、漏排或执行历史违规。'}</p>${s.delay_detail.length ? `<p>延误构成：${s.delay_detail.map(d => `${escape(d.id)} ${d.minutes} min × 关键程度 ${d.criticality}`).join('；')}</p>` : '<p>所有任务均按期完成。</p>'}</div></details>`).join('')}</section>
      <section class="sect"><h3><span class="no">3</span>同轴甘特图对比</h3><p class="desc">所有图统一为 ${data.start}—${clock(extent)}。同一任务在多行表示同时占用；斜纹为暂停等待，全部资源仍被保留。橙色虚线为事件时刻。</p><button class="small-btn" data-png="comparison">导出全部对比图 PNG</button>${[{name:'初始计划（对照）',plan:data.baseline_plan,changed_tasks:[]}, ...selected.strategies].map(s => `<div class="chart-card"><div class="chart-heading">${escape(s.name)}${s.name === selected.recommended ? '<span class="pill rec">推荐</span>' : s.compliant === false ? '<span class="pill no">一票否决</span>' : ''}</div>${gantt(s.plan, {extent, event:selected.event, changed:s.changed_tasks, label:s.name})}${planTable(s.plan)}</div>`).join('')}</section>`;
  }
  $('detail-toggle').onclick = () => { detailOpen = !detailOpen; $('detail').hidden = !detailOpen; $('detail-toggle').setAttribute('aria-expanded', String(detailOpen)); $('detail-toggle').innerHTML = `${detailOpen ? '收起详情' : '展示详情'} <span>${detailOpen ? '▴' : '▾'}</span>`; };

  function download(blob, filename) {
    const url = URL.createObjectURL(blob), link = document.createElement('a');
    link.href = url; link.download = filename; document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 10000);
  }
  $('export-log').onclick = () => {
    if (!logs.length) { fail(new Error('尚无进阶运行记录，请先进入进阶并回放一组事件。')); return; }
    download(new Blob([JSON.stringify({schema_version:1, exported_at:new Date().toISOString(), independent_events:true, selected_event:selected?.event ?? null, runs:logs}, null, 2)], {type:'application/json'}), 'run_log.json');
  };
  async function exportPng(kind) {
    const charts = kind === 'recommended' ? [$('result').querySelector('svg')] : [...$('detail').querySelectorAll('.chart-card svg')];
    if (!charts.length || !charts[0]) throw new Error('没有可导出的甘特图。');
    const exportRun = data, exportEvent = selected;
    const scale = 2, width = 980, chartH = 330, headerH = 110, height = headerH + charts.length * chartH + 55;
    const canvas = document.createElement('canvas'); canvas.width = width * scale; canvas.height = height * scale;
    const ctx = canvas.getContext('2d'); ctx.scale(scale, scale); ctx.fillStyle = 'white'; ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = '#1f2937'; ctx.font = 'bold 21px Microsoft YaHei, sans-serif'; ctx.fillText(kind === 'recommended' ? '推荐方案甘特图' : '初始计划与三策略对比', 30, 35);
    ctx.font = '14px Microsoft YaHei, sans-serif'; ctx.fillStyle = '#6b7280'; ctx.fillText(`seed ${exportRun.seed} · ${exportEvent.label} · 独立事件`, 30, 65);
    ctx.fillText('绿色 班组 / 蓝色 工具 / 橙色 新增 / 红色 超期 / 虚线 已改动 / 斜纹 暂停，资源保留', 30, 90);
    for (let i = 0; i < charts.length; i++) {
      const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(charts[i])], {type:'image/svg+xml;charset=utf-8'}));
      try {
        const picture = new Image(); picture.src = url; await picture.decode();
        ctx.fillStyle = '#1f2937'; ctx.font = 'bold 16px Microsoft YaHei, sans-serif';
        const label = charts[i].querySelector('title')?.textContent.split('；')[0] || '甘特图';
        ctx.fillText(label, 30, headerH + i * chartH + 24); ctx.drawImage(picture, 30, headerH + i * chartH + 40, 920, 295);
      } finally { URL.revokeObjectURL(url); }
    }
    ctx.font = '12px Microsoft YaHei, sans-serif'; ctx.fillStyle = '#6b7280'; ctx.fillText(`场景 ${exportRun.scenario_hash.slice(0,12)} · ${exportRun.scoring_version}`, 30, height - 15);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    if (!blob) throw new Error('PNG 生成失败');
    download(blob, `gantt_${kind}_${exportRun.seed}_${exportEvent.event.type}.png`);
  }
  document.addEventListener('click', async event => {
    const button = event.target.closest('[data-png]'); if (!button) return;
    button.disabled = true;
    try { await exportPng(button.dataset.png); } catch (error) { fail(error); }
    finally { button.disabled = false; }
  });

  $('batch').onclick = async () => {
    if (busy) return;
    const seed = Number($('seed').value);
    if (!Number.isInteger(seed) || seed < 0 || seed > 4294967281) { fail(new Error('三轮比较的 seed 必须是 0～4294967281 的整数')); return; }
    setBusy(true); $('error').hidden = true; $('status').textContent = '正在计算三轮独立事件对照…';
    try {
      const batch = await request('/api/batch', seed);
      batch.runs.forEach(run => saveRun(run, '三轮对照'));
      const types = ['insert_task', 'tool_failure'];
      $('batch-result').innerHTML = `<h3>三轮对照</h3><p class="desc">seed ${batch.seeds.join(' / ')}。两个事件按类型分别统计；只对合规结果求平均，未通过门槛的轮次保留。</p>${types.map(type => {
        const events = batch.runs.map(run => run.events.find(e => e.event.type === type));
        return `<h4>${type === 'insert_task' ? '紧急任务插入' : '工具临时失效'}</h4><div class="tw"><table><thead><tr><th>方案</th><th>合规轮数</th><th>平均延误 / min</th><th>平均按期率</th><th>平均改动</th><th>平均恢复 / min</th><th>平均分</th><th>推荐轮数</th></tr></thead><tbody>${['坚持原计划','全盘重来','局部调整'].map(name => {
          const all = events.map(e => e.strategies.find(s => s.name === name)); const legal = all.filter(s => s.compliant);
          const avg = fn => legal.length ? fmt(legal.reduce((sum,s) => sum + fn(s), 0) / legal.length) : '—';
          return `<tr><td>${name}</td><td>${legal.length}/3</td><td>${avg(s=>s.metrics.delay)}</td><td>${avg(s=>s.metrics.ontime/s.metrics.total*100)}${legal.length ? '%' : ''}</td><td>${avg(s=>s.metrics.changes)}</td><td>${avg(s=>s.metrics.recovery)}</td><td>${avg(s=>s.score)}</td><td>${events.filter(e=>e.recommended===name).length}/3</td></tr>`;
        }).join('')}</tbody></table></div><p class="small">${events.map((e,i) => `seed ${batch.seeds[i]}：${escape(e.recommended || '无方案通过推荐门槛')}`).join('；')}</p>`;
      }).join('')}`;
      $('batch-result').hidden = false;
      $('status').textContent = `三轮对照已完成：${batch.seeds.join(' / ')}${data ? ` · 上方单轮仍为 seed ${data.seed}` : ''}`;
    } catch (error) { fail(error); $('status').textContent = '三轮对照失败，可重试。'; }
    finally { setBusy(false); }
  };
  setMode(location.hash === '#advanced' ? 'advanced' : 'basic');
})();
