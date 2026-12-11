#requires -Version 7
param(
    [Parameter(Mandatory)][string]$Project,
    [Parameter(Mandatory)][string]$Region,
    [Parameter(Mandatory)][string]$Service,
    [Parameter(Mandatory)][uri]$SiteUrl
)

$ErrorActionPreference = 'Stop'
$cloudArgs = @('--project', $Project, '--region', $Region, '--format=json', '--quiet')
$deployment = gcloud run services describe $Service @cloudArgs | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect the Cloud Run service.' }
$active = @($deployment.status.traffic | Where-Object { $_.percent -gt 0 })
if ($active.Count -ne 1 -or $active[0].percent -ne 100 -or
    !$active[0].revisionName -or $deployment.status.url.TrimEnd('/') -ne $SiteUrl.GetLeftPart('Authority')) {
    throw 'SYS-01 requires the service HTTPS URL and a single revision carrying 100 percent of traffic.'
}

$revision = gcloud run revisions describe $active[0].revisionName @cloudArgs | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$revision.status.imageDigest) {
    throw 'Cannot inspect the image digest of the active Cloud Run revision.'
}
$runtime = [ordered]@{ spec = $revision.spec }
foreach ($setting in @('run.googleapis.com/cloudsql-instances', 'run.googleapis.com/cpu-throttling',
        'run.googleapis.com/execution-environment', 'run.googleapis.com/startup-cpu-boost',
        'autoscaling.knative.dev/minScale', 'autoscaling.knative.dev/maxScale')) {
    $runtime[$setting] = $revision.metadata.annotations.$setting
}
$runtimeJson = $runtime | ConvertTo-Json -Compress -Depth 50
$fingerprint = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
    [Text.Encoding]::UTF8.GetBytes($runtimeJson)))
[pscustomobject]@{
    revision = $active[0].revisionName
    image = $revision.status.imageDigest
    runtimeFingerprint = $fingerprint
} | ConvertTo-Json -Compress
