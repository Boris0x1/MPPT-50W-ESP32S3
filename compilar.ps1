param([string]$PythonCommand = '')
$ErrorActionPreference = 'Stop'
$articleRoot = $PSScriptRoot
$articleBuild = Join-Path $articleRoot '.build_campaign'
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
    & $articlePython -B -X utf8 'validacion_experimental/campana_175_revision/actualizar_localizadores.py'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron actualizar las referencias del artículo.' }
    & $articlePython -B -X utf8 'validacion_experimental/observacion_5/finalizar_revision.py'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron actualizar las referencias de la respuesta 5.' }
    $referenceHelper = 'validacion_experimental/observacion_6/finalizar_revision.py'
    if (Test-Path -LiteralPath $referenceHelper) {
        & $articlePython -B -X utf8 $referenceHelper
        if ($LASTEXITCODE -ne 0) { throw 'No se pudieron actualizar las referencias de la respuesta 6.' }
    }
    & $articlePython -B -X utf8 'revision_editorial/actualizar_localizadores.py'
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron actualizar las ubicaciones de las respuestas y la verificación editorial.' }
    & $articlePython -B -X utf8 $compileHelper Respuestas_observaciones
    if ($LASTEXITCODE -ne 0) { throw 'Fallo en las respuestas al evaluador.' }
    $articleDocuments = @('main', 'Respuestas_observaciones', 'Suplemento_R9', 'Suplemento_Campana_175', 'Suplemento_Incertidumbre', 'Suplemento_Presupuesto_Conservador', 'Informe_Verificacion_Campana_175')
    foreach ($documentName in $articleDocuments) {
        $compiledPdf = Join-Path $articleBuild ($documentName + '.pdf')
        Copy-Item -LiteralPath $compiledPdf -Destination (Join-Path $articleRoot ($documentName + '.pdf')) -Force
    }
    Write-Output 'Artículo, suplementos y respuestas compilados. Referencias cruzadas y desbordamientos comprobados.'
}
finally { Pop-Location }
