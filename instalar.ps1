# Configura o Transcritor no Windows (rode de novo se mudar a pasta de lugar):
#  1. tarefa no Agendador que liga o servidor ao entrar no Windows (sem janela);
#  2. host de native messaging, para o botão "Ligar" do menu da extensão.
# Uso: powershell -ExecutionPolicy Bypass -File instalar.ps1 [-ExtensaoId <id>]
param([string]$ExtensaoId)
$ErrorActionPreference = 'Stop'
$raiz   = $PSScriptRoot
$tarefa = 'Transcritor de áudios (localhost 5123)'
$host_  = 'com.transcritor.audios'

# ---------- id da extensão (procura onde a pasta "extensao" foi carregada) ----------
if (-not $ExtensaoId) {
  $pasta = Join-Path $raiz 'extensao'
  $bases = "$env:LOCALAPPDATA\Google\Chrome\User Data", "$env:LOCALAPPDATA\BraveSoftware\Brave-Browser\User Data", "$env:LOCALAPPDATA\Microsoft\Edge\User Data"
  $ids = foreach ($b in $bases) {
    foreach ($perfil in Get-ChildItem $b -Directory -ErrorAction SilentlyContinue) {
      foreach ($arq in 'Secure Preferences', 'Preferences') {
        $f = Join-Path $perfil.FullName $arq
        if (-not (Test-Path $f)) { continue }
        try { $exts = (Get-Content $f -Raw -Encoding UTF8 | ConvertFrom-Json).extensions.settings } catch { continue }
        if ($exts) { $exts.PSObject.Properties | Where-Object { $_.Value.path -eq $pasta } | ForEach-Object { $_.Name } }
      }
    }
  }
  $ids = @($ids | Sort-Object -Unique)
  if (-not $ids) { throw "Não achei a extensão carregada no navegador. Carregue a pasta extensao primeiro ou passe -ExtensaoId." }
} else { $ids = @($ExtensaoId) }
Write-Host "Extensão: $($ids -join ', ')"

# ---------- tarefa que liga o servidor ao entrar no Windows ----------
$acao = New-ScheduledTaskAction -Execute (Join-Path $raiz '.venv\Scripts\pythonw.exe') -Argument '-X utf8 servidor\servidor.py' -WorkingDirectory $raiz
$gatilho = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$ajustes = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $tarefa -Action $acao -Trigger $gatilho -Settings $ajustes -Description 'Servidor local do Transcritor de áudios (127.0.0.1:5123).' -Force | Out-Null
Write-Host "Tarefa criada: $tarefa"

# ---------- host de native messaging ----------
$manifesto = Join-Path $raiz "nativo\$host_.json"
[ordered]@{
  name            = $host_
  description     = 'Liga o servidor local do Transcritor de áudios'
  path            = 'host.bat'
  type            = 'stdio'
  allowed_origins = @($ids | ForEach-Object { "chrome-extension://$_/" })
} | ConvertTo-Json | ForEach-Object { [IO.File]::WriteAllText($manifesto, $_, (New-Object Text.UTF8Encoding($false))) }
foreach ($nav in 'Google\Chrome', 'BraveSoftware\Brave-Browser', 'Microsoft\Edge') {
  $chave = "HKCU:\Software\$nav\NativeMessagingHosts\$host_"
  New-Item -Path $chave -Force | Out-Null
  Set-Item -Path $chave -Value $manifesto
}
Write-Host "Host registrado: $manifesto"
Write-Host 'Pronto. Recarregue a extensão no navegador.'
