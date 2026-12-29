# One-time administrator step. Run it yourself: psql asks for the postgres password, and only psql sees it.
# Creates the SentinelLedger roles and databases on the existing PostgreSQL 17 server and writes their
# generated passwords to %LOCALAPPDATA%\SentinelLedger\local.env (outside the project and OneDrive).
# Nothing secret is printed.
param(
    [string]$PgBin = 'C:\Program Files\PostgreSQL\17\bin',
    [int]$Port = 5432,
    [string]$AdminUser = 'postgres',
    [string]$SecretsFile = (Join-Path $env:LOCALAPPDATA 'SentinelLedger\local.env'),
    [string]$ReportDir = (Join-Path $PSScriptRoot 'db-setup')
)
$ErrorActionPreference = 'Stop'

function New-Secret {
    $bytes = New-Object byte[] 24
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    $random.GetBytes($bytes)
    $random.Dispose()
    -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

# A rerun keeps the passwords already in the settings file.
$SecretsFile = [IO.Path]::GetFullPath($SecretsFile)
$old = @{}
if (Test-Path -LiteralPath $SecretsFile) {
    foreach ($line in [IO.File]::ReadAllLines($SecretsFile)) {
        if ($line -match '^([A-Z_]+)=(.*)$') { $old[$Matches[1]] = $Matches[2] }
    }
}
function Get-UrlPassword($url) {
    if ($url -match '^postgresql\+asyncpg://[a-z_]+:([A-Za-z0-9]{24,})@') { $Matches[1] } else { New-Secret }
}
$ownerPassword = Get-UrlPassword $old['OWNER_DATABASE_URL']
$testPassword = Get-UrlPassword $old['TEST_DATABASE_URL']
$appPassword = if ($old['APP_DB_PASSWORD'] -match '^[A-Za-z0-9]{24,}$') { $old['APP_DB_PASSWORD'] } else { New-Secret }

New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
$env:SENTINEL_OWNER_PW = $ownerPassword
$env:SENTINEL_TEST_PW = $testPassword
Write-Host "PostgreSQL will now ask for the '$AdminUser' password (server on 127.0.0.1:$Port)."
Push-Location -LiteralPath $ReportDir
try {
    & (Join-Path $PgBin 'psql.exe') -X -q -h 127.0.0.1 -p $Port -U $AdminUser -d postgres `
        -f (Join-Path $PSScriptRoot 'setup_local_postgres.sql')
    $code = $LASTEXITCODE
} finally {
    Pop-Location
    Remove-Item Env:SENTINEL_OWNER_PW, Env:SENTINEL_TEST_PW -ErrorAction SilentlyContinue
}
if ($code -ne 0) { throw "psql stopped with exit code $code. The settings file was not written." }

# Lines this script does not manage, such as API tokens, are kept.
$managed = 'OWNER_DATABASE_URL', 'APP_DB_ROLE', 'APP_DB_PASSWORD', 'DATABASE_URL', 'TEST_DATABASE_URL'
$extra = @($old.Keys | Where-Object { $managed -notcontains $_ } | ForEach-Object { "$_=$($old[$_])" })
New-Item -ItemType Directory -Force -Path (Split-Path $SecretsFile) | Out-Null
$server = "127.0.0.1:$Port"
[IO.File]::WriteAllLines($SecretsFile, [string[]](@(
    '# Local SentinelLedger database. Holds passwords: never commit or share this file.'
    "OWNER_DATABASE_URL=postgresql+asyncpg://sentinel_owner:$ownerPassword@$server/sentinelledger"
    'APP_DB_ROLE=sentinel_app'
    "APP_DB_PASSWORD=$appPassword"
    "DATABASE_URL=postgresql+asyncpg://sentinel_app:$appPassword@$server/sentinelledger"
    "TEST_DATABASE_URL=postgresql+asyncpg://sentinel_test:$testPassword@$server/sentinelledger_test"
) + $extra), (New-Object Text.UTF8Encoding($false)))

Write-Host "Settings written to $SecretsFile"
Write-Host "Changes to databases and roles on this server (=> means added):"
Compare-Object @(Get-Content (Join-Path $ReportDir 'before.txt')) @(Get-Content (Join-Path $ReportDir 'after.txt')) |
    ForEach-Object { "  $($_.SideIndicator) $($_.InputObject)" }
