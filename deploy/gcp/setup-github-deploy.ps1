# Run in Windows PowerShell with an authorized gcloud account and GitHub CLI.
$ErrorActionPreference = 'Stop'
$project = 'project-663e79c1-6672-4984-baf'
$region = 'asia-east1'
$service = 'joinpal-public'
$repo = '0wenGreatman/SE-group3-final-project'
$pool = 'joinpal-github-actions'
$provider = 'joinpal-main'
$accountName = 'joinpal-github-deployer'
$account = "$accountName@$project.iam.gserviceaccount.com"

function Invoke-Cloud {
    & gcloud @args --project $project --quiet
    if ($LASTEXITCODE -ne 0) { throw "gcloud failed: $($args[0..2] -join ' ')" }
}

function Invoke-GitHub {
    & gh @args
    if ($LASTEXITCODE -ne 0) { throw "gh failed: $($args[0..1] -join ' ')" }
}

$github = Invoke-GitHub api "repos/$repo" | ConvertFrom-Json
if (-not $github.permissions.push -or $github.default_branch -ne 'main') {
    throw 'This GitHub account must have write access to the JoinPal repository with main as its default branch.'
}
$live = Invoke-Cloud run services describe $service "--region=$region" '--format=json' | ConvertFrom-Json
$runtime = $live.spec.template.spec.serviceAccountName
if ($runtime -ne "joinpal-runtime@$project.iam.gserviceaccount.com") {
    throw 'The live service runtime identity does not match the documented JoinPal target.'
}
$image = $live.spec.template.spec.containers[0].image -replace '(@sha256:[0-9a-f]{64}|:[^/]+)$', ''
$pattern = '^asia-east1-docker\.pkg\.dev/' + [Regex]::Escape($project) + '/(?<repo>[a-z0-9_-]+)/[a-z0-9_/-]+$'
if ($image -notmatch $pattern) { throw 'Expected the live image in a Docker repository in the JoinPal project and region.' }
$registry = $Matches.repo
$number = Invoke-Cloud projects describe $project '--format=value(projectNumber)'
if ($number -notmatch '^\d+$') { throw 'Could not resolve the Google Cloud project number.' }

Invoke-Cloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com

$accounts = @(Invoke-Cloud iam service-accounts list "--filter=email=$account" '--format=value(email)')
if ($account -notin $accounts) {
    Invoke-Cloud iam service-accounts create $accountName '--display-name=JoinPal GitHub deployer'
}

$pools = @(Invoke-Cloud iam workload-identity-pools list '--location=global' '--format=value(name)')
$poolPath = "projects/$number/locations/global/workloadIdentityPools/$pool"
if ($poolPath -notin $pools) {
    Invoke-Cloud iam workload-identity-pools create $pool '--location=global' '--display-name=JoinPal GitHub Actions'
}

$providerPath = "$poolPath/providers/$provider"
$workflowRef = "$repo/.github/workflows/cloud-run.yml@refs/heads/main"
$mapping = 'google.subject=assertion.sub,attribute.repository_id=assertion.repository_id'
$condition = "assertion.repository_owner_id=='$($github.owner.id)' && assertion.repository_id=='$($github.id)' && assertion.ref=='refs/heads/main' && assertion.event_name=='push' && assertion.workflow_ref=='$workflowRef'"
$providers = @(Invoke-Cloud iam workload-identity-pools providers list "--workload-identity-pool=$pool" '--location=global' '--format=value(name)')
if (@($providers | Where-Object { $_ -ne $providerPath }).Count -ne 0) {
    throw 'The deployment identity pool contains an unexpected provider.'
}
if ($providerPath -notin $providers) {
    Invoke-Cloud iam workload-identity-pools providers create-oidc $provider "--workload-identity-pool=$pool" '--location=global' '--issuer-uri=https://token.actions.githubusercontent.com' "--attribute-mapping=$mapping" "--attribute-condition=$condition"
}
else {
    $existing = Invoke-Cloud iam workload-identity-pools providers describe $provider "--workload-identity-pool=$pool" '--location=global' '--format=json' | ConvertFrom-Json
    if ($existing.disabled -or $existing.oidc.issuerUri -ne 'https://token.actions.githubusercontent.com' -or $existing.attributeCondition -ne $condition -or $existing.attributeMapping.'attribute.repository_id' -ne 'assertion.repository_id') {
        throw 'The existing identity provider differs from the expected GitHub main-only trust policy.'
    }
}

$principal = "principalSet://iam.googleapis.com/$poolPath/attribute.repository_id/$($github.id)"
Invoke-Cloud iam service-accounts add-iam-policy-binding $account "--member=$principal" '--role=roles/iam.workloadIdentityUser' '--condition=None' | Out-Null
Invoke-Cloud artifacts repositories add-iam-policy-binding $registry "--location=$region" "--member=serviceAccount:$account" '--role=roles/artifactregistry.writer' '--condition=None' | Out-Null
Invoke-Cloud run services add-iam-policy-binding $service "--region=$region" "--member=serviceAccount:$account" '--role=roles/run.developer' '--condition=None' | Out-Null
Invoke-Cloud iam service-accounts add-iam-policy-binding $runtime "--member=serviceAccount:$account" '--role=roles/iam.serviceAccountUser' '--condition=None' | Out-Null

Invoke-GitHub variable set JOINPAL_IMAGE_REPOSITORY --repo $repo --body $image
Invoke-GitHub variable set JOINPAL_DEPLOY_SERVICE_ACCOUNT --repo $repo --body $account
Invoke-GitHub variable set JOINPAL_WIF_PROVIDER --repo $repo --body $providerPath
Write-Host 'GitHub deployment identity and repository variables are configured.'
