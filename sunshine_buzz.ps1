# Lançador do Buzz! para o Sunshine: arranca o server.py, mostra o código QR
# na TV durante uns segundos e só depois abre o PCSX2 com o jogo, para os
# comandos virtuais ficarem numerados antes de o PCSX2 os procurar.
# Quando o jogo fecha, ou com -Stop (Undo do Sunshine), fecha tudo.
# Os caminhos desta máquina vêm do .env (ver .env.example).

param(
    # Imagem do jogo: caminho completo, ou relativo a PS2_GAMES_DIR.
    [string]$Game,
    # 8 nos Buzz! normais; 4 nos Buzz! Junior.
    [ValidateSet(4, 8)]
    [int]$Players = 8,
    # Segundos com o QR no ecrã antes de abrir o jogo (Enter salta a espera).
    [int]$QrSeconds = 20,
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Port = 8765

$Config = @{ PCSX2_EXE = "C:\Program Files\PCSX2\pcsx2-qt.exe"; PS2_GAMES_DIR = "" }
$EnvFile = Join-Path $Root ".env"
if (Test-Path -LiteralPath $EnvFile) {
    foreach ($line in Get-Content -LiteralPath $EnvFile -Encoding UTF8) {
        if ($line -match '^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$') {
            $Config[$Matches[1]] = $Matches[2].Trim('"')
        }
    }
}

function Stop-Buzz {
    $killed = $false
    Get-Process pcsx2-qt -ErrorAction SilentlyContinue | ForEach-Object { $_ | Stop-Process -Force; $killed = $true }
    # Só o server.py deste projeto, para não fechar outros Pythons. O python.exe
    # do .venv lança o Python verdadeiro como processo filho, que também tem de
    # fechar (a linha de comandos dele já não tem o caminho do projeto).
    $all = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'"
    $ours = @($all | Where-Object { $_.CommandLine -like "*$Root*" -and $_.CommandLine -like "*server.py*" })
    $ids = @($ours.ProcessId) + @($all | Where-Object { $ours.ProcessId -contains $_.ParentProcessId }).ProcessId
    foreach ($id in $ids | Where-Object { $_ }) {
        Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
        $killed = $true
    }
    # O ViGEm demora um pouco a libertar os comandos virtuais.
    if ($killed) { Start-Sleep -Seconds 2 }
}

function Fail($message) {
    Stop-Buzz
    # A janela fecharia logo e a mensagem não chegava à TV.
    Write-Host $message -ForegroundColor Red
    Start-Sleep -Seconds 15
    exit 1
}

function Test-ServerReady {
    $client = New-Object Net.Sockets.TcpClient
    try { $client.Connect("127.0.0.1", $Port); return $true }
    catch { return $false }
    finally { $client.Dispose() }
}

if ($Stop) {
    Stop-Buzz
    exit 0
}
if (-not $Game) {
    Fail "Indica a imagem do jogo com -Game (caminho completo, ou relativo a PS2_GAMES_DIR no .env)."
}
if (-not [IO.Path]::IsPathRooted($Game)) {
    $Game = Join-Path $Config.PS2_GAMES_DIR $Game
}
if (-not (Test-Path -LiteralPath $Game)) {
    Fail "Não encontrei o jogo: $Game"
}
if (-not (Test-Path -LiteralPath $Config.PCSX2_EXE)) {
    Fail "Não encontrei o PCSX2: $($Config.PCSX2_EXE). Ajusta o PCSX2_EXE no .env."
}

# Uma sessão anterior que não fechou deixaria comandos virtuais a mais.
Stop-Buzz

# Janela própria, para o QR aparecer na TV e os toques ficarem visíveis.
$server = Start-Process -FilePath $Python -ArgumentList "server.py", "--players", $Players `
    -WorkingDirectory $Root -PassThru

$deadline = (Get-Date).AddSeconds(30)
while (-not (Test-ServerReady)) {
    if ($server.HasExited) { Fail "O server.py fechou ao arrancar (código $($server.ExitCode)). Corre-o à mão para ver o erro." }
    if ((Get-Date) -gt $deadline) { Fail "O server.py não respondeu na porta $Port." }
    Start-Sleep -Milliseconds 300
}

Write-Host "Lê o código QR na outra janela com o telemóvel (Firefox)."
for ($left = $QrSeconds; $left -gt 0; $left--) {
    Write-Host -NoNewline "`rO jogo abre em $left s (Enter para abrir já)... "
    try { if ([Console]::KeyAvailable -and [Console]::ReadKey($true).Key -eq "Enter") { break } } catch {}
    Start-Sleep -Seconds 1
}
Write-Host ""

try {
    # -nogui implica -batch: o PCSX2 sai quando o jogo fecha.
    $pcsx2 = Start-Process -FilePath $Config.PCSX2_EXE -ArgumentList "-nogui", "-fullscreen", "--", "`"$Game`"" -PassThru
    $pcsx2.WaitForExit()
}
finally {
    Stop-Buzz
}
