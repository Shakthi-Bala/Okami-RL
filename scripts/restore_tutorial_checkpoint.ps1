param([switch]$CloseGame)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root 'saves\20261019_125351Z_genichiro_tutorial_pre_fight\S0000.sl2'
$expected = 'd6f2a39fa81972d1350551fbc7b23a8017d438b513fd5301171616086a6b3cce'
$config = Join-Path $root 'saves\checkpoint.json'
if ($env:SEKIRO_CHECKPOINT) {
    if (-not $env:SEKIRO_CHECKPOINT_SHA256) { throw 'SEKIRO_CHECKPOINT needs SEKIRO_CHECKPOINT_SHA256.' }
    $source = $env:SEKIRO_CHECKPOINT; $expected = $env:SEKIRO_CHECKPOINT_SHA256.ToLowerInvariant()
} elseif (Test-Path -LiteralPath $config) {
    $pinned = Get-Content -LiteralPath $config -Raw | ConvertFrom-Json
    $source = if ([IO.Path]::IsPathRooted($pinned.path)) { $pinned.path } else { Join-Path $root $pinned.path }
    $expected = $pinned.sha256.ToLowerInvariant()
}
$saveCandidates = @(Get-ChildItem -LiteralPath (Join-Path $env:APPDATA 'Sekiro') -Recurse -Filter 'S0000.sl2')
if ($saveCandidates.Count -ne 1) { throw 'Expected one live save profile; refusing ambiguous restore.' }
$live = $saveCandidates[0].FullName
if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) {
    throw 'Checkpoint hash mismatch; no restore performed.'
}
$processes = @(Get-Process -Name sekiro -ErrorAction SilentlyContinue)
if ($processes.Count -gt 0 -and -not $CloseGame) { throw 'Close Sekiro first, or explicitly pass -CloseGame.' }
foreach ($gameProcess in $processes) { Stop-Process -Id $gameProcess.Id; $gameProcess.WaitForExit() }
if (@(Get-Process -Name sekiro -ErrorAction SilentlyContinue).Count -gt 0) { throw 'Sekiro is still running.' }
$snapshot = Join-Path $root ('saves\' + [DateTime]::UtcNow.ToString('yyyyMMdd_HHmmssfff') + 'Z_before_tutorial_restore')
New-Item -ItemType Directory -Path $snapshot | Out-Null
$preserved = Join-Path $snapshot 'S0000.sl2'
Copy-Item -LiteralPath $live -Destination $preserved
if ((Get-FileHash -LiteralPath $live -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $preserved -Algorithm SHA256).Hash) {
    throw 'Current-save preservation failed; no restore performed.'
}
Copy-Item -LiteralPath $source -Destination $live -Force
if ((Get-FileHash -LiteralPath $live -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) { throw 'Restore verification failed.' }
[PSCustomObject]@{Restored=$true;GameClosed=$true;Preserved=$preserved;Checkpoint=$source} | ConvertTo-Json
