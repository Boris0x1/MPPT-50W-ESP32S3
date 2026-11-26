param([switch]$SoloTemporales)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath.TrimEnd([IO.Path]::DirectorySeparatorChar)
$boundary = $projectRoot + [IO.Path]::DirectorySeparatorChar
if (!(Test-Path -LiteralPath (Join-Path $projectRoot 'main.tex'))) { throw 'No se reconoce la carpeta del artículo.' }
$integrityPath = Join-Path $PSScriptRoot 'integridad_revision_integral.json'
$integrity = Get-Content -LiteralPath $integrityPath -Raw | ConvertFrom-Json
$verified = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'verificacion_final.json') -Raw | ConvertFrom-Json
foreach ($document in $verified.final_documents) {
    $published = Join-Path $projectRoot ($document.document + '.pdf')
    if ((Get-FileHash -LiteralPath $published -Algorithm SHA256).Hash.ToLowerInvariant() -ne $document.sha256) {
        throw ('El PDF publicado no coincide con la verificación: ' + $document.document)
    }
}

$relativeTargets = @('.build_campaign')
if (!$SoloTemporales) {
    $relativeTargets += @('ENTREGA_ESP32S3_MPPT', 'Revision_Observacion_3_Campana_175.zip',
        'validacion_experimental/campana_175_revision/antes_revision_20261114_v2.zip')
}
$targets = @()
foreach ($relative in $relativeTargets) {
    $candidate = Join-Path $projectRoot $relative
    if (!(Test-Path -LiteralPath $candidate)) { continue }
    $resolved = (Resolve-Path -LiteralPath $candidate).ProviderPath
    $expected = [IO.Path]::GetFullPath($candidate)
    if (!$resolved.StartsWith($boundary, [StringComparison]::OrdinalIgnoreCase) -or
        ![String]::Equals($resolved, $expected, [StringComparison]::OrdinalIgnoreCase)) {
        throw ('Destino de limpieza fuera de la carpeta autorizada: ' + $resolved)
    }
    $item = Get-Item -LiteralPath $resolved -Force
    if ($item.LinkType -in @('Junction','SymbolicLink')) { throw ('No se elimina un enlace: ' + $resolved) }
    if ($item.PSIsContainer) {
        $children = @(Get-ChildItem -LiteralPath $resolved -Recurse -File -Force)
        $bytes = [long](($children | Measure-Object -Property Length -Sum).Sum)
        $count = $children.Count
    } else { $bytes = [long]$item.Length; $count = 1 }
    $targets += [pscustomobject]@{relative=$relative; absolute=$resolved; bytes=$bytes; files=$count; directory=$item.PSIsContainer}
}

# The extracted delivery can be removed only when the ZIP is a complete,
# byte-for-byte copy, including any files added since the first inventory.
$deliveryDir = Join-Path $projectRoot 'ENTREGA_ESP32S3_MPPT'
if (!$SoloTemporales -and (Test-Path -LiteralPath $deliveryDir)) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archive = [IO.Compression.ZipFile]::OpenRead((Join-Path $projectRoot 'ENTREGA_ESP32S3_MPPT.zip'))
    try {
        $files = @(Get-ChildItem -LiteralPath $deliveryDir -File -Recurse -Force)
        $entries = @($archive.Entries | Where-Object { !$_.FullName.EndsWith('/') })
        if ($files.Count -ne $entries.Count) { throw 'El ZIP no contiene exactamente los archivos de la entrega.' }
        foreach ($file in $files) {
            $relative = $file.FullName.Substring($deliveryDir.Length+1).Replace('\','/')
            $entry = $archive.GetEntry('ENTREGA_ESP32S3_MPPT/' + $relative)
            if ($null -eq $entry) { throw ('Falta en el ZIP: ' + $relative) }
            $stream = $entry.Open()
            $hasher = [Security.Cryptography.SHA256]::Create()
            try { $zipHash = [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-','').ToLowerInvariant() }
            finally { $stream.Dispose(); $hasher.Dispose() }
            if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -ne $zipHash) {
                throw ('La entrega difiere del ZIP: ' + $relative)
            }
        }
    } finally { $archive.Dispose() }
}

# All absolute destinations have been checked before any recursive deletion.
foreach ($target in $targets) {
    if ($target.directory) { Remove-Item -LiteralPath $target.absolute -Recurse -Force }
    else { Remove-Item -LiteralPath $target.absolute -Force }
}
$recordPath = Join-Path $PSScriptRoot 'limpieza_registro.json'
$operations = @()
if (Test-Path -LiteralPath $recordPath) {
    $previous = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
    $operations = @($previous.operations)
}
$operations += [pscustomobject]@{date='2026-11-15'; temporary_only=[bool]$SoloTemporales; removed=$targets}
$remaining = [long]((Get-ChildItem -LiteralPath $projectRoot -Recurse -File -Force | Measure-Object -Property Length -Sum).Sum)
$record = [pscustomobject]@{
    initial_workspace_bytes=[long]$integrity.initial_workspace_bytes
    after_cleanup_bytes=$remaining
    operations=$operations
    delivery_archive_preserved=$true
    raw_results_preserved=$true
}
$record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $recordPath -Encoding utf8
Write-Output ('Limpieza completada. Tamaño actual aproximado: {0:N2} MiB.' -f ($remaining/1MB))
