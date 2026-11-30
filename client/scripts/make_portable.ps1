# 打包回退脚本：electron-builder 的 rcedit 在部分 Windows 环境会报 0xc0000142，
# 此时直接用已生成的 win-unpacked 目录打绿色版 zip。
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$unpacked = Join-Path $root 'release\win-unpacked'
if (-not (Test-Path $unpacked)) {
    Write-Error "未找到 $unpacked，请先跑 electron-builder。"
}
$zip = Join-Path $root 'release\大树析研士-视频分析_绿色版_x64.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $unpacked '*') -DestinationPath $zip -Force
$fi = Get-Item $zip
Write-Host ("绿色版已生成: {0}  ({1:N0} 字节)" -f $fi.FullName, $fi.Length)
