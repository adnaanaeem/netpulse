<#
 Builds the Microsoft Store package (.msix) from the windowless PyInstaller output.
   .\packaging\msix\build_msix.ps1 -Source dist-store\NetPulse -Version 0.1.1.0 `
       -IdentityName "12345Publisher.NetPulse" -Publisher "CN=xxxxxxxx-xxxx-..." -PublisherDisplay "Your name" -Out NetPulse-Store-0.1.1.msix
 The three identity values are in Partner Center (your app > Product management > Product identity).
 The package is deliberately UNSIGNED: Microsoft signs it when it is certified.
#>
param(
  [Parameter(Mandatory)] [string] $Source,
  [Parameter(Mandatory)] [string] $Version,
  [Parameter(Mandatory)] [string] $Out,
  [string] $IdentityName = "NetPulse.Placeholder",
  [string] $Publisher = "CN=Placeholder",
  [string] $PublisherDisplay = "Placeholder"
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$stage = Join-Path ([IO.Path]::GetTempPath()) ("np-msix-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -Path (Join-Path $Source "*") -Destination $stage -Recurse
Copy-Item -Path (Join-Path $here "Assets") -Destination (Join-Path $stage "Assets") -Recurse
$m = (Get-Content (Join-Path $here "AppxManifest.xml.template") -Raw).
  Replace("@@IDENTITY_NAME@@", $IdentityName).Replace("@@PUBLISHER@@", $Publisher).
  Replace("@@PUBLISHER_DISPLAY@@", $PublisherDisplay).Replace("@@VERSION@@", $Version)
Set-Content -Path (Join-Path $stage "AppxManifest.xml") -Value $m -Encoding utf8
$tool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin" -Recurse -Filter makeappx.exe -ErrorAction SilentlyContinue |
  Where-Object { $_.FullName -match "\\x64\\" } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $tool) { throw "makeappx.exe (Windows SDK) was not found" }
& $tool.FullName pack /d $stage /p $Out /o 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) { throw "makeappx failed" }
Remove-Item -Recurse -Force $stage
"Built $Out ($([math]::Round((Get-Item $Out).Length / 1MB, 1)) MB). Identity: $IdentityName / $Publisher / $Version"
