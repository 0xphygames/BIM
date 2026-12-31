param(
  [Parameter(Mandatory=$true)][string]$InputIfc,
  [string]$OutputIfc = ".\modelo_cypecad.ifc",
  [string]$Mapping = ".\config\mapping.example.json",
  [string]$Report = ".\tqs2cype_report.json"
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $InputIfc)) { throw "IFC de entrada não encontrado: $InputIfc" }
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
  py -3.11 -m venv .venv
  .\.venv\Scripts\python.exe -m pip install --upgrade pip
  .\.venv\Scripts\python.exe -m pip install -e ".[test]"
}
.\.venv\Scripts\python.exe -m tqs2cype.cli $InputIfc --mapping $Mapping --output $OutputIfc --report $Report
