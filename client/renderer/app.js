const $ = (id) => document.getElementById(id);
const setStatus = (s) => { $('status').textContent = s; };

document.querySelectorAll('.tab').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((b) => b.classList.remove('active'));
    document.querySelectorAll('.panel').forEach((p) => p.classList.remove('active'));
    btn.classList.add('active');
    $('tab-' + btn.dataset.tab).classList.add('active');
    if (btn.dataset.tab === 'ip') loadIp();
  });
});

// ---------- 环境自检 ----------
(async function envCheck() {
  const r = await window.dashu.envCheck();
  const dot = $('envDot'), txt = $('envText');
  const payloadOk = !!(r && (r.ok === true || r.rc === 0));
  if (!payloadOk) { dot.className = 'dot bad'; txt.textContent = '后端不可用：' + (r && r.error ? r.error : '未知'); return; }
  const ok = r.python_ok && r.ffmpeg_ok && r.pillow_ok && r.scripts_ok;
  dot.className = 'dot ' + (ok ? 'ok' : 'bad');
  txt.textContent = `Python ${r.python} · ffmpeg ${r.ffmpeg_ok ? '已就绪' : '缺失'} · Pillow ${r.pillow_ok ? r.pillow : '缺失'} · 技能脚本 ${r.scripts_ok ? '已就绪' : '缺失'}`;
  setStatus(ok ? '环境就绪' : '环境不完整，部分功能不可用');
})();

// ---------- 视频蒸馏 ----------
$('dPick').addEventListener('click', async () => {
  const f = await window.dashu.openFile({ filters: [{ name: '视频', extensions: ['mp4', 'mov', 'mkv', 'avi', 'webm'] }] });
  if (f) $('dInput').value = f;
});
$('dPickT').addEventListener('click', async () => {
  const f = await window.dashu.openFile({ filters: [{ name: '文本', extensions: ['txt', 'md'] }] });
  if (f) $('dTranscript').value = f;
});
$('dPickD').addEventListener('click', async () => {
  const d = await window.dashu.openDir();
  if (d) $('dOut').value = d;
});
$('dRun').addEventListener('click', async () => {
  const input = $('dInput').value, outputDir = $('dOut').value;
  if (!input) { setStatus('请先选择视频文件'); return; }
  if (!outputDir) { setStatus('请先选择输出目录'); return; }
  $('dLog').textContent = '正在蒸馏，请稍候…（深度越大耗时越长）';
  setStatus('蒸馏运行中');
  const r = await window.dashu.distill({
    input, outputDir, depth: $('dDepth').value,
    transcript: $('dTranscript').value || '',
  });
  $('dLog').textContent = (r.stdout || '') + (r.stderr ? '\n\n[stderr]\n' + r.stderr : '');
  if (r.ok) {
    setStatus('蒸馏完成');
    const l = await window.dashu.listOutputs({ outputDir });
    $('dFiles').innerHTML = '';
    (l.items || []).forEach((it) => {
      const div = document.createElement('div');
      div.className = 'item';
      const a = document.createElement('span'); a.textContent = it.rel;
      const b = document.createElement('span'); b.textContent = (it.size / 1024).toFixed(1) + ' KB';
      div.appendChild(a); div.appendChild(b);
      $('dFiles').appendChild(div);
    });
    if (!(l.items || []).length) $('dFiles').textContent = '（产物为空）';
  } else {
    setStatus('蒸馏失败');
    $('dFiles').textContent = '（无产物）';
  }
});

// ---------- 文案生成 ----------
let lastCopy = null;
$('cRun').addEventListener('click', async () => {
  const topic = $('cTopic').value.trim();
  if (!topic) { setStatus('请填写主题'); return; }
  setStatus('文案生成中');
  const r = await window.dashu.copyGen({
    mode: $('cMode').value, topic, profile: $('cProfile').value,
    count: parseInt($('cCount').value || '3', 10),
    duration: parseInt($('cDur').value || '60', 10),
    seed: 0, extra: $('cExtra').value.trim(),
  });
  if (!r || !r.ok) { $('cOut').textContent = '生成失败：' + (r && r.error ? r.error : '未知'); setStatus('生成失败'); return; }
  lastCopy = r;
  $('cOut').innerHTML = '';
  (r.items || []).forEach((it) => {
    const d = document.createElement('div');
    d.className = 'draft';
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.textContent = `${r.kind} · ${r.profile} · 第 ${it.index} 条`;
    d.appendChild(meta);
    if (it.title) { const h = document.createElement('h3'); h.textContent = it.title; d.appendChild(h); }
    const t = document.createElement('div'); t.textContent = it.text; d.appendChild(t);
    if ((it.forbidden_hits || []).length) {
      const w = document.createElement('div');
      w.className = 'warn';
      w.textContent = '命中禁用词：' + it.forbidden_hits.join('、');
      d.appendChild(w);
    }
    $('cOut').appendChild(d);
  });
  setStatus('文案生成完成');
});
$('cSave').addEventListener('click', async () => {
  if (!lastCopy) { setStatus('尚无文案可导出'); return; }
  const p = await window.dashu.saveFile({ defaultPath: '文案.txt' });
  if (!p) return;
  const text = (lastCopy.items || []).map((it, i) =>
    `—— 第 ${it.index} 条 ${it.title || ''} ——\n${it.text}`).join('\n\n');
  const r = await window.dashu.writeText({ path: p, text });
  setStatus(r.ok ? `已导出 ${r.bytes} 字节 → ${p}` : '导出失败：' + r.error);
});
$('cToRender').addEventListener('click', async () => {
  if (!lastCopy) { setStatus('尚无文案可出片'); return; }
  const it = (lastCopy.items || [])[0];
  $('rTitle').value = it.title || lastCopy.kind;
  $('rBody').value = it.text;
  document.querySelector('.tab[data-tab="render"]').click();
  setStatus('已把第 1 条送入出片面板');
});

// ---------- 人设档案 ----------
let ipLoaded = false;
async function loadIp() {
  if (ipLoaded) return;
  const r = await window.dashu.ipList();
  $('ipList').innerHTML = '';
  (r.items || []).forEach((it) => {
    const div = document.createElement('div');
    div.className = 'item';
    const a = document.createElement('span'); a.textContent = it.title + '（' + it.file + '）';
    a.style.cursor = 'pointer';
    a.addEventListener('click', async () => {
      const rr = await window.dashu.ipRead({ name: it.file });
      $('ipText').textContent = rr.ok ? rr.text : '读取失败：' + rr.error;
    });
    const b = document.createElement('span'); b.textContent = it.bytes + ' B';
    div.appendChild(a); div.appendChild(b);
    $('ipList').appendChild(div);
  });
  if (!(r.items || []).length) $('ipList').textContent = '（随包未携带档案，可在 client_resources/ip 放置 md 文件）';
  ipLoaded = true;
}

// ---------- 竖屏出片 ----------
$('rPickImg').addEventListener('click', async () => {
  const f = await window.dashu.openFile({ filters: [{ name: '图片', extensions: ['jpg', 'jpeg', 'png', 'webp'] }] });
  if (f) $('rImage').value = f;
});
$('rPickOut').addEventListener('click', async () => {
  const d = await window.dashu.openDir();
  if (d) $('rOut').value = d;
});
$('rRun').addEventListener('click', async () => {
  const out = $('rOut').value;
  if (!out) { setStatus('请先选择输出目录'); return; }
  setStatus('出片中…');
  const r = await window.dashu.render({
    title: $('rTitle').value, body: $('rBody').value, footer: $('rFooter').value,
    out, image: $('rImage').value || '', seconds: parseInt($('rSeconds').value || '6', 10),
  });
  $('rLog').textContent = JSON.stringify(r, null, 2);
  $('rOpenMp4').dataset.path = r.mp4 || '';
  setStatus(r.ok ? `出片完成：${r.mp4}` : '出片失败');
});
$('rOpen').addEventListener('click', () => { if ($('rOut').value) window.dashu.openPath($('rOut').value); });
$('rOpenMp4').addEventListener('click', () => { const p = $('rOpenMp4').dataset.path; if (p) window.dashu.openPath(p); });

// ---------- 对标分析（第5页） ----------
let lastRadar = null;
let radarSel = -1;

function bar(v, max) {
  const w = Math.max(2, Math.round((v / max) * 60));
  return `<span style="width:${w}px"></span>`;
}

function renderRadar(r) {
  lastRadar = r;
  radarSel = -1;
  const box = $('xOut');
  box.innerHTML = '';
  if (!r || !r.ok) {
    box.textContent = '分析失败：' + (r && r.error ? r.error : '未知');
    return;
  }
  (r.cards || []).forEach((c, i) => {
    const d = document.createElement('div');
    d.className = 'draft item';
    d.dataset.idx = String(i);
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.textContent = `#${c.index} 总分 ${c.score.total} · 定位匹配 ${c.score.fit}/5 · 数据信号 ${c.score.signal}/5 · 可改编性 ${c.score.adapt}/5`;
    const h = document.createElement('h3');
    h.textContent = c.title;
    const angle = document.createElement('div');
    angle.textContent = '改编角度：' + c.angle;
    const sub = document.createElement('div');
    sub.className = 'sub';
    sub.innerHTML = `<span class="badge">来源</span>${r.source.replace(/\\/g, '/').split('/').pop()}`;
    const bars = document.createElement('div');
    bars.className = 'bar';
    bars.innerHTML = bar(c.score.fit, 5) + bar(c.score.signal, 5) + bar(c.score.adapt, 5);
    d.appendChild(meta); d.appendChild(h); d.appendChild(bars); d.appendChild(angle); d.appendChild(sub);
    d.addEventListener('click', () => {
      box.querySelectorAll('.item').forEach((x) => x.classList.remove('sel'));
      d.classList.add('sel');
      radarSel = i;
    });
    box.appendChild(d);
  });
  if (!(r.cards || []).length) box.textContent = '（未解析出对标卡，请检查文件格式）';
  setStatus(`对标分析完成：${r.count} 条 · ${r.positioning}`);
}

$('xPick').addEventListener('click', async () => {
  const f = await window.dashu.openFile({ filters: [{ name: '对标数据', extensions: ['json', 'csv', 'md', 'txt'] }] });
  if (f) $('xFile').value = f;
});
$('xRun').addEventListener('click', async () => {
  const file = $('xFile').value;
  if (!file) { setStatus('请先选择对标文件'); return; }
  $('xOut').textContent = '分析中…';
  setStatus('对标分析中');
  const r = await window.dashu.radarAnalyze({
    file, positioning: $('xPos').value.trim(),
    limit: parseInt($('xLimit').value || '20', 10),
  });
  renderRadar(r);
});
$('xTpl').addEventListener('click', async () => {
  const r = await window.dashu.radarTemplate({ topic: $('xPos').value.trim() });
  if (!r || !r.ok) { setStatus('模板读取失败'); return; }
  const box = $('xOut');
  box.innerHTML = '<div class="draft"><h3>对标卡字段</h3>' +
    r.card_fields.map((f) => '· ' + f).join('<br>') +
    '<div class="meta" style="margin-top:8px">工作流</div>' +
    r.workflow.map((f, i) => `${i + 1}. ${f}`).join('<br>') +
    '<div class="meta" style="margin-top:8px">' + r.event_anchor + '</div></div>';
  setStatus('已载入对标卡模板');
});
$('xSend').addEventListener('click', () => {
  if (!lastRadar || radarSel < 0) { setStatus('请先在右侧点选一张对标卡'); return; }
  const c = lastRadar.cards[radarSel];
  $('wTopic').value = c.title.slice(0, 120);
  $('wSource').value = lastRadar.source;
  document.querySelector('.tab[data-tab="writing"]').click();
  setStatus('已带入写稿线：' + c.title.slice(0, 40));
});

// ---------- 写稿线（第6页） ----------
let lastWriting = null;
$('wRun').addEventListener('click', async () => {
  const topic = $('wTopic').value.trim();
  if (!topic) { setStatus('请填写主题'); return; }
  $('wOut').textContent = '生成中…';
  setStatus('写稿生成中');
  const r = await window.dashu.writingGenerate({
    topic, kind: $('wKind').value, profile: $('wProfile').value,
    source: $('wSource').value || '', boundary: $('wBoundary').value.trim(),
  });
  if (!r || !r.ok) {
    $('wOut').textContent = '生成失败：' + (r && r.error ? r.error : '未知');
    setStatus('写稿生成失败');
    return;
  }
  lastWriting = r;
  const hs = r.hook_strength || {};
  const box = $('wOut');
  box.innerHTML = '';
  const d = document.createElement('div');
  d.className = 'draft';
  const meta = document.createElement('div');
  meta.className = 'meta';
  meta.textContent = `${r.kind_name} · ${r.profile}（${r.tone}）· 钩子强度：反常识 ${hs['反常识'] || 0} / 提问 ${hs['提问'] || 0} / 数字锚 ${hs['数字锚'] || 0}`;
  const h = document.createElement('h3');
  h.textContent = r.topic;
  d.appendChild(meta); d.appendChild(h);
  const sk = document.createElement('div');
  sk.innerHTML = '<div class="badge">骨架</div>' + r.skeleton.map((s) => '· ' + s).join('<br>');
  const dr = document.createElement('div');
  dr.style.marginTop = '12px';
  dr.innerHTML = '<div class="badge">草稿</div>';
  const pre = document.createElement('div');
  pre.style.whiteSpace = 'pre-wrap';
  pre.textContent = r.draft;
  dr.appendChild(pre);
  d.appendChild(sk); d.appendChild(dr);
  if ((r.forbidden_hits || []).length) {
    const w = document.createElement('div');
    w.className = 'warn';
    w.textContent = '命中禁用词：' + r.forbidden_hits.join('、');
    d.appendChild(w);
  }
  const disc = document.createElement('div');
  disc.className = 'meta';
  disc.style.marginTop = '8px';
  disc.textContent = r.disclaimer;
  d.appendChild(disc);
  box.appendChild(d);
  setStatus('写稿生成完成');
});
$('wSave').addEventListener('click', async () => {
  if (!lastWriting) { setStatus('尚无草稿可导出'); return; }
  const p = await window.dashu.saveFile({ defaultPath: '草稿.txt' });
  if (!p) return;
  const text = `主题：${lastWriting.topic}\n体裁：${lastWriting.kind_name}\n人设：${lastWriting.profile}\n\n[骨架]\n` +
    lastWriting.skeleton.map((s) => '· ' + s).join('\n') + `\n\n[草稿]\n${lastWriting.draft}\n\n${lastWriting.disclaimer}\n`;
  const r = await window.dashu.writeText({ path: p, text });
  setStatus(r.ok ? `已导出 ${r.bytes} 字节 → ${p}` : '导出失败：' + r.error);
});
$('wToRender').addEventListener('click', () => {
  if (!lastWriting) { setStatus('尚无草稿可出片'); return; }
  $('rTitle').value = lastWriting.topic;
  $('rBody').value = lastWriting.draft;
  document.querySelector('.tab[data-tab="render"]').click();
  setStatus('已把草稿送入出片面板');
});
