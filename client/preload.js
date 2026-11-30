const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('dashu', {
  envCheck: () => ipcRenderer.invoke('env:check'),
  distill: (p) => ipcRenderer.invoke('video:distill', p),
  listOutputs: (p) => ipcRenderer.invoke('outputs:list', p),
  copyGen: (p) => ipcRenderer.invoke('copy:gen', p),
  ipList: () => ipcRenderer.invoke('ip:list'),
  ipRead: (p) => ipcRenderer.invoke('ip:read', p),
  render: (p) => ipcRenderer.invoke('render:make', p),
  radarAnalyze: (p) => ipcRenderer.invoke('radar:analyze', p),
  radarTemplate: (p) => ipcRenderer.invoke('radar:template', p || {}),
  writingGenerate: (p) => ipcRenderer.invoke('writing:gen', p),
  openFile: (opts) => ipcRenderer.invoke('dialog:openFile', opts || {}),
  openDir: (opts) => ipcRenderer.invoke('dialog:openDir', opts || {}),
  saveFile: (opts) => ipcRenderer.invoke('dialog:saveFile', opts || {}),
  openPath: (p) => ipcRenderer.invoke('shell:openPath', p),
  showInFolder: (p) => ipcRenderer.invoke('shell:showInFolder', p),
  readText: (p) => ipcRenderer.invoke('fs:readText', p),
  writeText: (p) => ipcRenderer.invoke('fs:writeText', p),
});
