# Uruchamia agenta na wlasnym komputerze. Przelacznik -Cicho: praca w tle z harmonogramu.
param([switch]$Cicho)
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"
if ($Cicho) { Start-Transcript -Path "$PSScriptRoot\log.txt" | Out-Null }

function Koniec($tekst) {
    Write-Host ""; Write-Host "PROBLEM: $tekst" -ForegroundColor Yellow
    if ($Cicho) { Stop-Transcript | Out-Null } else { Read-Host "Naciśnij Enter, aby zamknąć" | Out-Null }
    exit 1
}
function Znajdz-Pythona {
    $kandydaci = @(Get-Command py, python -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike "*WindowsApps*" } | ForEach-Object { $_.Source })
    $kandydaci += @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    foreach ($k in $kandydaci) {
        & $k -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
        if ($LASTEXITCODE -eq 0) { return $k }
    }
}
function Znajdz-Ollame {
    $o = Get-Command ollama -ErrorAction SilentlyContinue
    if ($o) { return $o.Source }
    $p = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    if (Test-Path $p) { return $p }
}
function Ollama-Dziala {
    try { Invoke-RestMethod "http://127.0.0.1:11434/api/version" -TimeoutSec 3 | Out-Null; return $true } catch { return $false }
}

# 1. Python i biblioteki (we wlasnym folderze .venv)
$venv = "$PSScriptRoot\.venv\Scripts\python.exe"
if (-not (Test-Path $venv)) {
    $py = Znajdz-Pythona
    if (-not $py) {
        if ($Cicho) { Koniec "Brak Pythona." }
        Write-Host "Instaluję Pythona..."
        winget install --id Python.Python.3.12 -e --source winget
        $py = Znajdz-Pythona
        if (-not $py) { Koniec "Python się nie zainstalował. Pobierz go z python.org i uruchom START ponownie." }
    }
    Write-Host "Przygotowuję biblioteki..."
    & $py -m venv "$PSScriptRoot\.venv"
}
& $venv -c "import duckdb, pandas, numpy"
if ($LASTEXITCODE -ne 0) {
    & $venv -m pip install --quiet duckdb pandas numpy
    if ($LASTEXITCODE -ne 0) { Koniec "Nie udało się zainstalować bibliotek Pythona." }
}

# 2. Ollama
$ollama = Znajdz-Ollame
if (-not $ollama) {
    if ($Cicho) { Koniec "Brak Ollamy." }
    Write-Host "Instaluję Ollamę..."
    winget install --id Ollama.Ollama -e --source winget
    $ollama = Znajdz-Ollame
    if (-not $ollama) { Koniec "Ollama się nie zainstalowała. Pobierz ją z ollama.com i uruchom START ponownie." }
}
if (-not (Ollama-Dziala)) {
    Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden
    foreach ($i in 1..30) { Start-Sleep 1; if (Ollama-Dziala) { break } }
    if (-not (Ollama-Dziala)) { Koniec "Ollama nie odpowiada. Uruchom ją z menu Start i spróbuj ponownie." }
}

# 3. Model dobrany raz i zapamietany, bo zmiana modelu zepsulaby porownywalnosc ocen
$plik = "$PSScriptRoot\model.txt"
if (Test-Path $plik) { $model = (Get-Content $plik -TotalCount 1).Trim() }
else {
    $vram = 0
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { $vram = [int](@(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits)[0]) }
    $ram = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB
    $model = if ($vram -ge 12000) { "qwen3:14b" } elseif ($ram -ge 12 -or $vram -ge 7500) { "qwen3:8b" } else { "qwen3:4b" }
    Write-Host ("Pamięć RAM: {0:N0} GB, pamięć karty NVIDIA: {1:N0} GB. Wybrany model: {2}" -f $ram, ($vram / 1024), $model)
}
& $ollama show $model | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Pobieram model $model (kilka GB, tylko za pierwszym razem)..."
    & $ollama pull $model
    if ($LASTEXITCODE -ne 0) { Koniec "Nie udało się pobrać modelu." }
}
Set-Content $plik $model

# 4. Czytanie, rozliczanie i nauka
Write-Host "Agent pracuje. Jedna konferencja może zająć kilka minut."
& $venv "$PSScriptRoot\czytnik\lokalnie.py" $model
if ($LASTEXITCODE -ne 0) { Koniec "Agent przerwał pracę. Skopiuj tekst z tego okna i wklej go Claude." }
if ($Cicho) { Stop-Transcript | Out-Null; exit 0 }
Start-Process "$PSScriptRoot\czytnik\raport_lokalny.html"

# 5. Codzienna praca w tle, tylko za zgoda
if (-not (Get-ScheduledTask -TaskName "Trading_agent" -ErrorAction SilentlyContinue)) {
    $odp = Read-Host "Uruchamiać agenta codziennie o 18:00 w tle? (T/N)"
    if ($odp -match "^[tT]") {
        $a = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$PSScriptRoot\start.ps1`" -Cicho"
        $t = New-ScheduledTaskTrigger -Daily -At "18:00"
        $u = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 12)
        if (Register-ScheduledTask -TaskName "Trading_agent" -Action $a -Trigger $t -Settings $u) { Write-Host "Gotowe. Jeśli komputer będzie wyłączony, agent ruszy po włączeniu." }
        else { Write-Host "Nie udało się dodać zadania do harmonogramu." -ForegroundColor Yellow }
    }
}
Read-Host "Koniec. Naciśnij Enter, aby zamknąć" | Out-Null
