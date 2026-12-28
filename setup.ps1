# Prepara um PC com Windows para jogar: instala o que faltar (Python, PCSX2,
# ViGEm Bus Driver, Visual C++), cria o .venv e o .env, espera pela BIOS e pelos
# jogos, configura o PCSX2 e abre a porta na firewall.
# Pode correr as vezes que for preciso: salta o que já estiver feito.
# Uso: duplo clique no instalar.cmd.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"  # Sem isto, os downloads no PowerShell 5.1 são muito lentos.
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = $PSScriptRoot
$Port = 8765
$RuleName = "Buzz (porta $Port)"
$EnvFile = Join-Path $Root ".env"
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$Downloads = Join-Path $env:TEMP "buzzct-setup"

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "   $text" -ForegroundColor Green }

function Install-Download($Name, $Url, $Sha256, $Arguments, [switch]$Admin) {
    # Descarrega, confirma que o ficheiro é o esperado e instala.
    New-Item -ItemType Directory -Force $Downloads | Out-Null
    $file = Join-Path $Downloads "$Name.exe"
    Write-Host "   A descarregar $Name..."
    Invoke-WebRequest -Uri $Url -OutFile $file -UseBasicParsing
    if ($Sha256) {
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $Sha256) { throw "O download de $Name não é o esperado. Não foi instalado." }
    }
    else {
        # O endereço da Microsoft dá sempre a versão mais recente: confirma-se a assinatura.
        $signature = Get-AuthenticodeSignature -LiteralPath $file
        if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notlike "*O=Microsoft Corporation*") {
            throw "O download de $Name não está assinado pela Microsoft. Não foi instalado."
        }
    }
    Write-Host "   A instalar $Name (aceita o pedido do Windows, se aparecer)..."
    $options = @{ FilePath = $file; ArgumentList = $Arguments; Wait = $true; PassThru = $true }
    if ($Admin) { $options.Verb = "RunAs" }
    $process = Start-Process @options
    # 3010 e 1641: instalado, falta reiniciar.
    if ($process.ExitCode -in 3010, 1641) { $script:NeedsReboot = $true }
    elseif ($process.ExitCode -ne 0) { throw "A instalação de $Name falhou (código $($process.ExitCode))." }
}

function Test-Python($Exe, $Options) {
    # 64 bits e 3.10 ou mais recente. O atalho da Microsoft Store falha aqui, como deve.
    try {
        $path = & $Exe @Options -c "import sys; print(sys.executable if sys.version_info >= (3, 10) and sys.maxsize > 2**32 else '')" 2>$null
        if ($LASTEXITCODE -eq 0 -and $path) { return "$path".Trim() }
    }
    catch {}
}

function Find-Python {
    foreach ($version in "-3.12", "-3.13", "-3") {
        $path = Test-Python "py" @($version)
        if ($path) { return $path }
    }
    foreach ($exe in "python", "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe") {
        $path = Test-Python $exe @()
        if ($path) { return $path }
    }
}

function Get-EnvValue($Key) {
    if (Test-Path -LiteralPath $EnvFile) {
        foreach ($line in Get-Content -LiteralPath $EnvFile -Encoding UTF8) {
            if ($line -match "^\s*$Key\s*=\s*(.+?)\s*$") { return $Matches[1].Trim('"') }
        }
    }
}

function Find-Pcsx2 {
    $installed = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*" -ErrorAction SilentlyContinue |
        Where-Object { $_.PSObject.Properties["DisplayName"] -and $_.DisplayName -like "PCSX2*" -and $_.PSObject.Properties["InstallLocation"] -and $_.InstallLocation } |
        ForEach-Object { Join-Path $_.InstallLocation "pcsx2-qt.exe" }
    foreach ($exe in @(Get-EnvValue "PCSX2_EXE") + @($installed) + "$env:ProgramFiles\PCSX2\pcsx2-qt.exe") {
        if ($exe -and (Test-Path -LiteralPath $exe)) { return $exe }
    }
}

function Wait-ForFiles($What, $Folder, $Check) {
    # A pasta abre no Explorador e o script espera até os ficheiros lá estarem.
    if (& $Check) { return }
    New-Item -ItemType Directory -Force $Folder | Out-Null
    Start-Process explorer.exe "`"$Folder`""
    do {
        Write-Host "   Falta $What. Copia para: $Folder" -ForegroundColor Yellow
        Read-Host "   Carrega em Enter quando estiver" | Out-Null
    } until (& $Check)
}

function Invoke-Python {
    & $VenvPython @args
    if ($LASTEXITCODE -ne 0) { throw "Falhou: python $args" }
}

function Main {
    $script:NeedsReboot = $false
    if (-not [Environment]::Is64BitOperatingSystem) { throw "É preciso Windows de 64 bits." }
    # O Windows não carrega bibliotecas em caminhos com mais de 259 caracteres (WinError 206).
    if ($Root.Length -gt 170) { throw "O caminho desta pasta é demasiado comprido. Move o projeto para, por exemplo, C:\buzzct." }

    Step "Python"
    $python = Find-Python
    if (-not $python) {
        Install-Download "Python" "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe" `
            "67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB" "/quiet InstallAllUsers=0 PrependPath=1"
        $python = Find-Python
        if (-not $python) { throw "O Python foi instalado, mas não o encontrei. Reinicia o PC e corre isto outra vez." }
    }
    Ok $python

    Step "Visual C++ (o PCSX2 precisa dele)"
    $runtime = Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" -ErrorAction SilentlyContinue
    if (-not $runtime -or $runtime.Installed -ne 1) {
        Install-Download "VisualC++" "https://aka.ms/vs/17/release/vc_redist.x64.exe" $null "/install /quiet /norestart" -Admin
    }
    Ok "instalado"

    Step "PCSX2"
    $pcsx2 = Find-Pcsx2
    if (-not $pcsx2) {
        Install-Download "PCSX2" "https://github.com/PCSX2/pcsx2/releases/download/v2.8.2/pcsx2-v2.8.2-windows-x64-installer.exe" `
            "3422F3705CCC641B7E4FDF3F280D635D05C3C8B53A56C3AF55D9DF115BDCF768" "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -Admin
        $pcsx2 = Find-Pcsx2
        if (-not $pcsx2) { throw "O PCSX2 foi instalado, mas não o encontrei. Põe o caminho no PCSX2_EXE do .env." }
    }
    Ok $pcsx2

    Step "ViGEm Bus Driver (comandos virtuais)"
    if (-not (Get-Service ViGEmBus -ErrorAction SilentlyContinue)) {
        Install-Download "ViGEmBus" "https://github.com/nefarius/ViGEmBus/releases/download/v1.22.0/ViGEmBus_1.22.0_x64_x86_arm64.exe" `
            "89220A7865076B342892F98865F3499FB7C4CFD673159E89D352C360FD014C6A" "/exenoui /qn /norestart" -Admin
    }
    Ok "instalado"

    Step "Dependências do projeto"
    # Um .venv copiado de outro PC existe, mas não funciona.
    if (-not (Test-Python $VenvPython @())) {
        & $python -m venv --clear (Join-Path $Root ".venv")
        if ($LASTEXITCODE -ne 0) { throw "Não consegui criar o .venv." }
    }
    # Sem isto, o vgamepad não reconhece o ViGEm 1.22 e tenta instalar por cima um mais antigo.
    $env:VGAMEPAD_SKIP_VIGEMBUS_INSTALL = "true"
    Invoke-Python -m pip install --quiet --disable-pip-version-check -r (Join-Path $Root "requirements.txt")
    Ok "instaladas"

    Step "Configuração (.env)"
    if (-not (Test-Path -LiteralPath $EnvFile)) { Copy-Item (Join-Path $Root ".env.example") $EnvFile }
    if ((Get-EnvValue "PCSX2_EXE") -ne $pcsx2) {
        $lines = @(Get-Content -LiteralPath $EnvFile -Encoding UTF8 | Where-Object { $_ -notmatch "^\s*PCSX2_EXE\s*=" }) + "PCSX2_EXE=$pcsx2"
        [IO.File]::WriteAllLines($EnvFile, [string[]]$lines)  # UTF-8 sem BOM.
    }
    Ok $EnvFile

    Step "BIOS e jogos"
    $games = Get-EnvValue "PS2_GAMES_DIR"
    if (-not $games) { $games = Join-Path $Root "jogos" }
    $bios = Get-EnvValue "BIOS_DIR"
    if (-not $bios) { $bios = Join-Path $Root "bios" }
    Push-Location $Root
    try {
        Wait-ForFiles "a BIOS da PS2 (.bin)" $bios {
            & $VenvPython configure_pcsx2.py --check-bios
            $LASTEXITCODE -eq 0
        }
        Wait-ForFiles "pelo menos um jogo Buzz! (.iso)" $games {
            # Em duas linhas: o ConvertFrom-Json do 5.1 devolve a lista como um só objeto.
            $found = & $VenvPython games.py | ConvertFrom-Json
            @($found | Where-Object { $_.buzz }).Count -gt 0
        }
        Ok "encontrados"

        Step "Definições do PCSX2"
        while (Get-Process pcsx2-qt -ErrorAction SilentlyContinue) {
            Read-Host "   O PCSX2 está aberto. Fecha-o e carrega em Enter" | Out-Null
        }
        Invoke-Python configure_pcsx2.py
    }
    finally { Pop-Location }

    Step "Rede"
    $commands = @()
    if (-not (Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue)) {
        # Só esta porta, só a partir da rede local e só em redes privadas.
        $commands += "New-NetFirewallRule -DisplayName '$RuleName' -Direction Inbound -Protocol TCP -LocalPort $Port -RemoteAddress LocalSubnet -Action Allow -Profile Private | Out-Null"
    }
    foreach ($network in Get-NetConnectionProfile | Where-Object { $_.NetworkCategory -eq "Public" }) {
        Write-Host "   A rede '$($network.Name)' está como pública, e assim os telemóveis não chegam ao PC." -ForegroundColor Yellow
        if ((Read-Host "   É a tua rede de casa? Escreve s para a passar a privada") -eq "s") {
            $commands += "Set-NetConnectionProfile -InterfaceIndex $($network.InterfaceIndex) -NetworkCategory Private"
        }
    }
    if ($commands) {
        Write-Host "   A alterar a rede (aceita o pedido do Windows)..."
        $script = "`$ErrorActionPreference = 'Stop'; try { $($commands -join '; ') } catch { exit 1 }"
        $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
        $process = Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList "-NoProfile", "-EncodedCommand", $encoded
        if ($process.ExitCode -ne 0) { throw "Não consegui alterar a rede." }
    }
    Ok "porta $Port aberta na rede local"

    if ($script:NeedsReboot) {
        Write-Host "`nQuase: reinicia o PC e depois abre o jogar.cmd." -ForegroundColor Yellow
        return
    }

    Step "Teste dos comandos virtuais"
    Invoke-Python -c "import vgamepad; vgamepad.VX360Gamepad(); vgamepad.VDS4Gamepad()"
    Ok "funcionam"

    Write-Host "`nTudo pronto. Para jogar, abre o jogar.cmd." -ForegroundColor Green
}

try { Main }
catch {
    Write-Host "`nERRO: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Resolve isto e corre o instalar.cmd outra vez: ele continua onde ficou."
    exit 1
}
