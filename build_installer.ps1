# Genera la app (onedir) y compila el instalador en un solo paso.
# Uso:  powershell -ExecutionPolicy Bypass -File build_installer.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "==> 1/2  Empaquetando la app con PyInstaller (onedir)..." -ForegroundColor Cyan
python -m PyInstaller --noconfirm --distpath dist_qt --workpath build_qt "Generador Descripciones Qt.spec"

# Inno Setup puede quedar en Program Files (instalacion por-maquina) o en
# LOCALAPPDATA\Programs (instalacion por-usuario, p. ej. via winget).
$isccCandidates = @(
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
$iscc = $isccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($iscc) {
    Write-Host "==> 2/2  Compilando el instalador con Inno Setup ($iscc)..." -ForegroundColor Cyan
    & $iscc "installer.iss"
    Write-Host "`nListo. El instalador quedo en la carpeta:  installer_output\" -ForegroundColor Green
} else {
    Write-Host "`nInno Setup no esta instalado." -ForegroundColor Yellow
    Write-Host "1) Descargalo gratis de https://jrsoftware.org/isdl.php e instala 'Inno Setup 6'."
    Write-Host "2) Vuelve a correr este script (o abre 'installer.iss' en Inno Setup y presiona Compilar)."
}
