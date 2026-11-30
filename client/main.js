const { app, BrowserWindow, ipcMain, dialog, shell } = require('electron');
const path = require('path');
const { spawn } = require('child_process');
const fs = require('fs');

// 打包后：renderer/preload 在 app.asar 内；backend 必须按 unpacked 的真实落点取，
// 否则 Python 无法从 asar 虚拟路径读取脚本。开发态 __dirname 即 client/。
const IS_PACKAGED = app.isPackaged;
const BACKEND_DIR = IS_PACKAGED ? path.join(process.resourcesPath, 'app.asar.unpacked', 'backend') : path.join(__dirname, 'backend');
const RESOURCES_DIR = IS_PACKAGED ? path.join(process.resourcesPath, 'client_resources') : path.join(__dirname, 'client_resources');

function pythonExe() {
  return process.env.DASHU_PYTHON || 'python';
}

function runBridge(args, opts = {}) {
  return new Promise((resolve) => {
    const child = spawn(pythonExe(), [path.join(BACKEND_DIR, opts.script || 'bridge.py'), ...args], {
      windowsHide: true,
      env: { ...process.env, PYTHONIOENCODING: 'utf-8', DASHU_RES: RESOURCES_DIR },
    });
    let outBuf = '';
    let errBuf = '';
    child.stdout.on('data', (d) => { outBuf += d.toString(); });
    child.stderr.on('data', (d) => { errBuf += d.toString(); });
    child.on('error', (e) => resolve({ ok: false, error: String(e) }));
    child.on('close', (code) => {
      let payload = null;
      const idx = outBuf.indexOf('__JSON__');
      if (idx >= 0) {
        try { payload = JSON.parse(outBuf.slice(idx + 8).trim()); } catch (e) { payload = null; }
      }
      if (!payload) {
        payload = { ok: false, error: '未获得 JSON 输出', stderr: errBuf.slice(-3000), stdout: outBuf.slice(-3000), rc: code };
      }
      payload.rc = payload.rc !== undefined ? payload.rc : code;
      resolve(payload);
    });
  });
}

function createWindow() {
  const win = new BrowserWindow({
    width: 1280, height: 860, minWidth: 1024, minHeight: 700,
    title: '大树析研士-视频分析',
    backgroundColor: '#11141a',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false },
  });
  win.loadFile(path.join(__dirname, 'renderer', 'index.html'));
  if (process.env.DASHU_SMOKE) {
    const fs2 = require('fs');
    const logFile = process.env.DASHU_SMOKE_LOG || path.join(app.getPath('temp'), 'dashu_smoke.log');
    const lines = [];
    win.webContents.once('did-finish-load', async () => {
      lines.push('LOADED ' + new Date().toISOString());
      const r = await runBridge(['check_env'], { script: 'bridge.py' });
      lines.push('ENV ' + JSON.stringify(r));
      const c = await runBridge(['--mode', 'moments', '--topic', '冒烟测试', '--count', '1'], { script: 'copy_engine.py' });
      lines.push('COPY ' + JSON.stringify(c).slice(0, 600));
      const i = await runBridge(['list'], { script: 'ip_profiles.py' });
      lines.push('IP ' + JSON.stringify(i).slice(0, 600));
      const rd = await runBridge(['analyze', '--file', path.join(RESOURCES_DIR, 'radar', 'sample_benchmarks.md'),
        '--positioning', '选科 高一 顺序', '--limit', '20'], { script: 'radar_bridge.py' });
      lines.push('RADAR ' + JSON.stringify(rd).slice(0, 600));
      const wg = await runBridge(['--topic', '冒烟测试', '--profile', 'dashulaoshi', '--kind', 'oral',
        '--boundary', '不承诺结果'], { script: 'writing_engine.py' });
      lines.push('WRITING ' + JSON.stringify(wg).slice(0, 600));
      lines.push('SMOKE_DONE');
      fs2.writeFileSync(logFile, lines.join('\n'), 'utf8');
      app.quit();
    });
  }
}

app.whenReady().then(() => {
  createWindow();
  app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
});

app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });

ipcMain.handle('env:check', () => runBridge(['check_env'], { script: 'bridge.py' }));
ipcMain.handle('video:distill', (_e, p) => runBridge([
  '--input', p.input, '--output-dir', p.outputDir, '--depth', p.depth || 'quick',
  ...(p.transcript ? ['--transcript', p.transcript] : []),
], { script: 'bridge.py' }));
ipcMain.handle('outputs:list', (_e, p) => runBridge(['list_outputs', '--output-dir', p.outputDir], { script: 'bridge.py' }));
ipcMain.handle('copy:gen', (_e, p) => runBridge([
  '--mode', p.mode, '--topic', p.topic, '--profile', p.profile || 'dashulaoshi',
  '--count', String(p.count || 3), '--duration', String(p.duration || 60),
  '--seed', String(p.seed || 0), '--extra', p.extra || '',
], { script: 'copy_engine.py' }));
ipcMain.handle('ip:list', () => runBridge(['list'], { script: 'ip_profiles.py' }));
ipcMain.handle('ip:read', (_e, p) => runBridge(['read', p.name], { script: 'ip_profiles.py' }));
ipcMain.handle('render:make', (_e, p) => runBridge([
  '--title', p.title || '大树析研士', '--body', p.body || '', '--footer', p.footer || '大树析研士 · 视频分析',
  '--out', p.out, ...(p.image ? ['--image', p.image] : []),
  '--seconds', String(p.seconds || 6), '--fps', String(p.fps || 24),
  ...(p.audio ? ['--audio', p.audio] : []),
], { script: 'render_engine.py' }));

ipcMain.handle('radar:analyze', (_e, p) => runBridge([
  'analyze', '--file', p.file || '', '--positioning', p.positioning || '',
  '--limit', String(p.limit || 20),
], { script: 'radar_bridge.py' }));
ipcMain.handle('radar:template', (_e, p) => runBridge([
  'template', '--topic', (p && p.topic) || '',
], { script: 'radar_bridge.py' }));
ipcMain.handle('writing:gen', (_e, p) => runBridge([
  '--topic', p.topic || '', '--profile', p.profile || 'dashulaoshi',
  '--kind', p.kind || 'oral', '--source', p.source || '',
  '--boundary', p.boundary || '',
], { script: 'writing_engine.py' }));

ipcMain.handle('dialog:openFile', async (_e, opts) => {
  const r = await dialog.showOpenDialog({ properties: ['openFile'], filters: opts.filters });
  return r.canceled ? null : r.filePaths[0];
});
ipcMain.handle('dialog:openDir', async (_e, opts) => {
  const r = await dialog.showOpenDialog({ properties: ['openDirectory', 'createDirectory'] });
  return r.canceled ? null : r.filePaths[0];
});
ipcMain.handle('dialog:saveFile', async (_e, opts) => {
  const r = await dialog.showSaveDialog({ defaultPath: opts.defaultPath });
  return r.canceled ? null : r.filePath;
});
ipcMain.handle('shell:openPath', (_e, p) => shell.openPath(p));
ipcMain.handle('shell:showInFolder', (_e, p) => shell.showItemInFolder(p));
ipcMain.handle('fs:readText', (_e, p) => {
  try { return { ok: true, text: fs.readFileSync(p, 'utf8') }; }
  catch (e) { return { ok: false, error: String(e) }; }
});
ipcMain.handle('fs:writeText', (_e, p) => {
  try {
    fs.mkdirSync(path.dirname(p.path), { recursive: true });
    fs.writeFileSync(p.path, p.text || '', 'utf8');
    return { ok: true, path: p.path, bytes: Buffer.byteLength(p.text || '', 'utf8') };
  } catch (e) { return { ok: false, error: String(e) }; }
});
