param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("create", "link")]
    [string]$Command,

    [string]$BaseUrl = $env:JIRA_BASE_URL,
    [string]$Email = $env:JIRA_EMAIL,
    [string]$ApiToken = $env:JIRA_API_TOKEN,
    [string]$ProjectKey = $env:JIRA_PROJECT_KEY,
    [string]$CreateCsv = (Join-Path $PSScriptRoot "wf_401_507_bulk_create.csv"),
    [string]$LinksCsv = (Join-Path $PSScriptRoot "wf_401_507_links.csv"),
    [string]$StateJson = (Join-Path $PSScriptRoot "jira_issue_key_map.json"),
    [string]$StoryPointsField = $env:JIRA_STORY_POINTS_FIELD,
    [string]$ExternalIdField = $env:JIRA_EXTERNAL_ID_FIELD,
    [string]$SprintPlanField = $env:JIRA_SPRINT_PLAN_FIELD,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Require-Value {
    param(
        [string]$Value,
        [string]$Label
    )

    if ([string]::IsNullOrWhiteSpace($Value)) {
        throw "Missing required value: $Label"
    }
    return $Value
}

function Get-AuthHeaders {
    param(
        [string]$UserEmail,
        [string]$Token
    )

    $bytes = [System.Text.Encoding]::UTF8.GetBytes("${UserEmail}:${Token}")
    $encoded = [System.Convert]::ToBase64String($bytes)
    return @{
        Authorization = "Basic $encoded"
        Accept = "application/json"
        "Content-Type" = "application/json"
    }
}

function New-AdfParagraph {
    param([string]$Text)

    return @{
        type = "paragraph"
        content = @(
            @{
                type = "text"
                text = $Text
            }
        )
    }
}

function Convert-TextToAdf {
    param([string]$Text)

    $normalized = ($Text -replace "`r`n", "`n")
    $blocks = New-Object System.Collections.Generic.List[object]
    $rawBlocks = $normalized -split "`n`n"

    foreach ($rawBlock in $rawBlocks) {
        $lines = @($rawBlock -split "`n" | ForEach-Object { $_.TrimEnd() } | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
        if ($lines.Count -eq 0) {
            continue
        }

        $isBulletList = $true
        foreach ($line in $lines) {
            if (-not $line.StartsWith("- ")) {
                $isBulletList = $false
                break
            }
        }

        if ($isBulletList) {
            $items = @()
            foreach ($line in $lines) {
                $items += @{
                    type = "listItem"
                    content = @(
                        (New-AdfParagraph -Text $line.Substring(2))
                    )
                }
            }

            $blocks.Add(@{
                type = "bulletList"
                content = $items
            })
            continue
        }

        foreach ($line in $lines) {
            $blocks.Add((New-AdfParagraph -Text $line))
        }
    }

    if ($blocks.Count -eq 0) {
        $blocks.Add((New-AdfParagraph -Text $Text))
    }

    return @{
        type = "doc"
        version = 1
        content = @($blocks)
    }
}

function Invoke-JiraJson {
    param(
        [string]$Method,
        [string]$Url,
        [hashtable]$Headers,
        [object]$Payload
    )

    if ($null -eq $Payload) {
        return Invoke-RestMethod -Method $Method -Uri $Url -Headers $Headers
    }

    $body = $Payload | ConvertTo-Json -Depth 20
    return Invoke-RestMethod -Method $Method -Uri $Url -Headers $Headers -Body $body
}

function New-IssuePayload {
    param(
        [pscustomobject]$Row,
        [string]$Key,
        [string]$PointsField,
        [string]$IdField,
        [string]$PlanField
    )

    $descriptionText = $Row.Description
    if ([string]::IsNullOrWhiteSpace($PlanField) -and -not [string]::IsNullOrWhiteSpace($Row."Dependency Notes")) {
        $descriptionText = @"
$($Row.Description)

Planning Notes:
- External ID: $($Row."External ID")
- Sprint Plan: $($Row."Sprint Plan")
- Dependency Notes: $($Row."Dependency Notes")
"@
    }

    $fields = @{
        project = @{ key = $Key }
        summary = $Row.Summary
        issuetype = @{ name = $Row."Issue Type" }
        description = (Convert-TextToAdf -Text $descriptionText)
        labels = @($Row.Labels -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        priority = @{ name = $Row.Priority }
    }

    if (-not [string]::IsNullOrWhiteSpace($PointsField)) {
        $fields[$PointsField] = [int]$Row."Story Points"
    }
    if (-not [string]::IsNullOrWhiteSpace($IdField)) {
        $fields[$IdField] = $Row."External ID"
    }
    if (-not [string]::IsNullOrWhiteSpace($PlanField)) {
        $fields[$PlanField] = $Row."Sprint Plan"
    }

    return @{ fields = $fields }
}

function Run-Create {
    $resolvedBaseUrl = Require-Value -Value $BaseUrl -Label "-BaseUrl or JIRA_BASE_URL"
    $resolvedEmail = Require-Value -Value $Email -Label "-Email or JIRA_EMAIL"
    $resolvedToken = Require-Value -Value $ApiToken -Label "-ApiToken or JIRA_API_TOKEN"
    $resolvedProjectKey = Require-Value -Value $ProjectKey -Label "-ProjectKey or JIRA_PROJECT_KEY"
    $headers = Get-AuthHeaders -UserEmail $resolvedEmail -Token $resolvedToken
    $rows = Import-Csv -Path $CreateCsv
    $issueMap = @{}

    foreach ($row in $rows) {
        $payload = New-IssuePayload -Row $row -Key $resolvedProjectKey -PointsField $StoryPointsField -IdField $ExternalIdField -PlanField $SprintPlanField

        if ($DryRun) {
            $payload | ConvertTo-Json -Depth 20
            $issueMap[$row."External ID"] = "DRYRUN-$($row.'External ID')"
            continue
        }

        $response = Invoke-JiraJson -Method "POST" -Url "$resolvedBaseUrl/rest/api/3/issue" -Headers $headers -Payload $payload
        $issueMap[$row."External ID"] = [string]$response.key
        Write-Host "Created $($row.'External ID') -> $($response.key)"
    }

    $issueMap | ConvertTo-Json -Depth 5 | Set-Content -Path $StateJson -Encoding UTF8
    Write-Host "Saved issue key map to $StateJson"
}

function Run-Link {
    $resolvedBaseUrl = Require-Value -Value $BaseUrl -Label "-BaseUrl or JIRA_BASE_URL"
    $resolvedEmail = Require-Value -Value $Email -Label "-Email or JIRA_EMAIL"
    $resolvedToken = Require-Value -Value $ApiToken -Label "-ApiToken or JIRA_API_TOKEN"
    $headers = Get-AuthHeaders -UserEmail $resolvedEmail -Token $resolvedToken
    $rows = Import-Csv -Path $LinksCsv
    $issueMap = Get-Content -Path $StateJson -Raw | ConvertFrom-Json -AsHashtable

    foreach ($row in $rows) {
        $inward = $issueMap[$row."Source External ID"]
        $outward = $issueMap[$row."Destination External ID"]
        $payload = @{
            type = @{ name = $row."Link Type" }
            inwardIssue = @{ key = $inward }
            outwardIssue = @{ key = $outward }
            comment = (Convert-TextToAdf -Text $row.Notes)
        }

        if ($DryRun) {
            $payload | ConvertTo-Json -Depth 20
            continue
        }

        Invoke-JiraJson -Method "POST" -Url "$resolvedBaseUrl/rest/api/3/issueLink" -Headers $headers -Payload $payload | Out-Null
        Write-Host "Linked $inward $($row.'Link Type') $outward"
    }
}

if ($Command -eq "create") {
    Run-Create
} else {
    Run-Link
}