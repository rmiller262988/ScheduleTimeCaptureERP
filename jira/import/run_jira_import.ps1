param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$LauncherArgs
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent (Split-Path -Parent $ScriptDir)
$EnvFile = if ($env:JIRA_ENV_FILE) { $env:JIRA_ENV_FILE } else { Join-Path $ScriptDir ".env" }
$PythonBin = if ($env:PYTHON_BIN) { $env:PYTHON_BIN } else { Join-Path $RootDir ".venv/Scripts/python.exe" }

if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#")) {
            return
        }
        $parts = $line -split "=", 2
        if ($parts.Count -eq 2) {
            [System.Environment]::SetEnvironmentVariable($parts[0], $parts[1])
        }
    }
}

if (-not (Test-Path $PythonBin)) {
    throw "Python executable not found at $PythonBin"
}

Set-Location $RootDir
& $PythonBin "jira/import/jira_import_launcher.py" @LauncherArgs
exit $LASTEXITCODE