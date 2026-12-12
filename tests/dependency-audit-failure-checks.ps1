$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

$repo = Split-Path $PSScriptRoot -Parent
$fixture = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))
Push-Location $repo
try {
    $npmOutput = npm audit --audit-level=high --registry=http://127.0.0.1:1/ --fetch-retries=0 --fetch-timeout=2000 2>&1
    $npmExit = $LASTEXITCODE
    $npmOutput | Out-Host
    if ($npmExit -eq 0 -or ($npmOutput -join "`n") -notmatch 'audit endpoint returned an error') {
        throw 'Expected npm audit to fail because its advisory endpoint was unreachable.'
    }

    # Use a real package reference in an isolated, nondeployable project; the local audit source has no advisory data.
    $project = Join-Path $fixture.FullName 'AuditFixture.csproj'
    @'
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup>
  <ItemGroup><PackageReference Include="Newtonsoft.Json" Version="13.0.3" /></ItemGroup>
</Project>
'@ | Set-Content -LiteralPath $project
    $source = New-Item -ItemType Directory -Path (Join-Path $fixture.FullName 'empty-advisories')
    [xml]$config = Get-Content (Join-Path $repo 'build\nuget-audit.config') -Raw
    $config.configuration.auditSources.add.SetAttribute('value', $source.FullName)
    $configPath = Join-Path $fixture.FullName 'NuGet.Config'
    $config.Save($configPath)
    $nugetOutput = dotnet restore $project --configfile $configPath --force-evaluate -p:NuGetAudit=true -p:NuGetAuditMode=all -p:NuGetAuditLevel=high '-p:WarningsAsErrors=NU1900%3BNU1903%3BNU1904%3BNU1905' 2>&1
    $nugetExit = $LASTEXITCODE
    $nugetOutput | Out-Host
    if ($nugetExit -eq 0 -or ($nugetOutput -join "`n") -notmatch '\berror NU1905\b' -or
        ($nugetOutput -join "`n") -match '\berror (?!NU1905\b)') {
        throw 'Expected NuGet restore to fail specifically on NU1905 (missing advisory data).'
    }
    Write-Host 'Verified both dependency audits fail closed when advisory data is unavailable.'
} finally {
    Pop-Location
    $fixture.Delete($true)
}
exit 0
