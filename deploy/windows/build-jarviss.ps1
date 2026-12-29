param(
    [string]$Python = "python",
    [string]$OutputDir = "dist"
)

$ErrorActionPreference = "Stop"

Write-Host "Building JARVISs Windows package..."
& $Python -m pip install --upgrade pip
& $Python -m pip install . pyinstaller
& $Python -m PyInstaller --noconfirm --clean --name JARVISs --onedir --windowed `
    --distpath $OutputDir `
    --collect-all openjarvis `
    --add-data "configs;configs" `
    --add-data "frontend;frontend" `
    src/openjarvis/cli/__main__.py

Write-Host "Build finished. Output: $OutputDir\JARVISs"
