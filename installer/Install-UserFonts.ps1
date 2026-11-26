param(
    [Parameter(Mandatory=$true)][string]$SourceDirectory
)
$ErrorActionPreference = 'Stop'
$fontFiles = Get-ChildItem -LiteralPath $SourceDirectory -File -Recurse | Where-Object { $_.Extension -in '.ttf','.otf' }
if (-not $fontFiles) {
    Write-Host 'No hay fuentes autorizadas para instalar.'
    exit 0
}
$target = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Fonts'
New-Item -ItemType Directory -Path $target -Force | Out-Null
$registryPath = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts'
New-Item -Path $registryPath -Force | Out-Null
foreach ($font in $fontFiles) {
    $destination = Join-Path $target $font.Name
    Copy-Item -LiteralPath $font.FullName -Destination $destination -Force
    $kind = if ($font.Extension -eq '.otf') { 'OpenType' } else { 'TrueType' }
    $displayName = [IO.Path]::GetFileNameWithoutExtension($font.Name) + " ($kind)"
    New-ItemProperty -Path $registryPath -Name $displayName -Value $destination -PropertyType String -Force | Out-Null
}
Add-Type -Namespace Native -Name Fonts -MemberDefinition '[System.Runtime.InteropServices.DllImport("user32.dll", SetLastError=true)] public static extern System.IntPtr SendMessageTimeout(System.IntPtr hWnd, uint Msg, System.UIntPtr wParam, System.IntPtr lParam, uint fuFlags, uint uTimeout, out System.UIntPtr lpdwResult);'
$result = [UIntPtr]::Zero
[Native.Fonts]::SendMessageTimeout([IntPtr]0xffff,0x001D,[UIntPtr]::Zero,[IntPtr]::Zero,2,1000,[ref]$result) | Out-Null
Write-Host "Fuentes instaladas: $($fontFiles.Count)"
