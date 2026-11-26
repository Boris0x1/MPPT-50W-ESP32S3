param([string]$PythonCommand = '')
$ErrorActionPreference = 'Stop'
$articleRoot = Split-Path -Parent $PSScriptRoot
$articlePython = $PythonCommand
if ([string]::IsNullOrWhiteSpace($articlePython)) {
    $pythonProgram = Get-Command python -ErrorAction SilentlyContinue
    if ($null -eq $pythonProgram) { throw 'Se requiere Python con pypdf; indique -PythonCommand con su ruta.' }
    $articlePython = $pythonProgram.Source
}
Push-Location -LiteralPath $articleRoot
try {
    & $articlePython -B -c 'import pypdf'
    if ($LASTEXITCODE -ne 0) { throw 'Python necesita el paquete pypdf.' }
    $compileHelper = 'validacion_experimental/campana_175_revision/compilar_revision.py'
    & $articlePython -B -X utf8 $compileHelper main Suplemento_R9 Suplemento_Campana_175 Suplemento_Incertidumbre Suplemento_Presupuesto_Conservador Informe_Verificacion_Campana_175
    if ($LASTEXITCODE -ne 0) { throw 'Fallo en la compilación del artículo o suplementos.' }
    & $articlePython -B -X utf8 'revision_editorial/actualizar_localizadores.py'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron actualizar las ubicaciones verificadas.' }
    & $articlePython -B -X utf8 $compileHelper Respuestas_observaciones
    if ($LASTEXITCODE -ne 0) { throw 'Fallo en las respuestas al evaluador.' }
    & $articlePython -B -X utf8 'reproducibilidad/actualizar_indices_documentos.py'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron actualizar los índices de consulta.' }
    Write-Output 'PDF organizados, compilados y con referencias actualizadas. Consulte docs/.'
}
finally { Pop-Location }
