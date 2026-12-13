param(
    [ValidateSet('CreateSql', 'PrepareRuntime', 'Deploy', 'Smoke')]
    [Parameter(Mandatory = $true)]
    [string]$Stage,
    [string]$Commit = 'b023d4af66afa147587c2d4071ce590cd1ffbf17',
    [switch]$RestoreTarget,
    [ValidatePattern('^[a-z][a-z0-9]{0,10}$')]
    [string]$PerformanceRun,
    [ValidateSet(2, 4)]
    [int]$PerformanceMaxInstances = 2,
    [ValidateRange(0, 4)]
    [int]$PerformanceMinInstances = 0
)

$ErrorActionPreference = 'Stop'
$project = 'project-663e79c1-6672-4984-baf'
$region = 'asia-east1'
$operator = 'joinpalsystem@gmail.com'
$service = 'joinpal-final-qa'
$instance = 'joinpal-final-qa-db'
$database = 'joinpal_qa'
$databaseUser = 'joinpal_qa_app'
$runtimeName = 'joinpal-final-qa-run'
$runtime = "$runtimeName@$project.iam.gserviceaccount.com"
$secret = 'joinpal-final-qa-db-url'
$containerConcurrency = 40
if ($RestoreTarget) {
    $service = 'joinpal-final-qa-restore'
    $instance = 'joinpal-final-qa-restore-db'
    $runtimeName = 'joinpal-final-qa-restore-run'
    $runtime = "$runtimeName@$project.iam.gserviceaccount.com"
    $secret = 'joinpal-final-qa-restore-db-url'
}
if (!$PerformanceRun -and ($PerformanceMaxInstances -ne 2 -or $PerformanceMinInstances -ne 0)) {
    throw 'Only performance services may use a different instance limit.'
}
$appCpu = '1'
$appMemory = '512Mi'
$startupPeriod = 5
$perfEnvYaml = ''
$minScaleYaml = ''
if ($PerformanceRun) {
    if ($RestoreTarget -or $Stage -notin @('Deploy', 'Smoke')) {
        throw 'Performance runs use a separate schema on the existing acceptance instance.'
    }
    $service = "joinpal-final-qa-pf-$PerformanceRun"
    $database = "joinpal_pf_$PerformanceRun"
    $databaseUser = "joinpal_pf_$PerformanceRun"
    $secret = "$service-db-url"
    $containerConcurrency = 120
    $appCpu = '2'
    $appMemory = '2Gi'
    $startupPeriod = 2
    $perfEnvYaml = @"
            - name: UVICORN_WORKERS
              value: '2'
            - name: DB_POOL_SIZE
              value: '8'
            - name: DB_MAX_OVERFLOW
              value: '4'
            - name: DB_SNAPSHOT_POOL_SIZE
              value: '12'
            - name: DB_SNAPSHOT_MAX_OVERFLOW
              value: '4'
"@
    if ($PerformanceMinInstances -gt 0) {
        $minScaleYaml = "`n        autoscaling.knative.dev/minScale: '$PerformanceMinInstances'"
    }
}
$connection = "${project}:${region}:${instance}"
$mailpit = 'docker.io/axllent/mailpit@sha256:e22dce5b36f93c77082e204a3942fb6b283b7896e057458400a4c88344c3df68'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path

function Cloud {
    & gcloud @args "--project=$project" "--account=$operator" --quiet
    if ($LASTEXITCODE -ne 0) {
        throw "gcloud operation failed ($($args[0..2] -join ' '))."
    }
}

function New-Password {
    [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant()
}

function Invoke-SqlApi([string]$Method, [string]$Path, $Body) {
    $credential = Cloud auth print-access-token
    $parameters = @{
        Method = $Method
        Uri = "https://sqladmin.googleapis.com/sql/v1beta4/projects/$project/$Path"
        Headers = @{ Authorization = "Bearer $credential" }
    }
    if ($null -ne $Body) {
        $parameters.ContentType = 'application/json'
        $parameters.Body = ConvertTo-Json -InputObject $Body -Depth 10 -Compress
    }
    try {
        Invoke-RestMethod @parameters
    }
    catch {
        $status = [int]$_.Exception.Response.StatusCode
        throw "Cloud SQL API $Method $Path failed (HTTP $status)."
    }
}

function Wait-SqlOperation($Operation) {
    Cloud sql operations wait $Operation.name --timeout=900 | Out-Null
}

if ($Stage -eq 'Smoke') {
    $stamp = [DateTimeOffset]::UtcNow.ToOffset([TimeSpan]::FromHours(8))
    $runId = "cloud-smoke-$($stamp.ToString('yyyyMMdd-HHmmss'))-$((New-Password).Substring(0, 6))"
    $logs = Join-Path $root "output/test-runs/$runId"
    $report = Join-Path $root "output/documents/JoinPal-SMK-$runId.md"
    New-Item -Path $logs -ItemType Directory | Out-Null
    $status = 'BLOCKED'
    $reference = ''
    try {
        $before = Cloud run services describe $service "--region=$region" '--format=json' | ConvertFrom-Json
        $traffic = @($before.status.traffic | Where-Object { $_.percent -gt 0 })
        $revision = $before.status.latestReadyRevisionName
        $target = "https://$service-$(Cloud projects describe $project '--format=value(projectNumber)').$region.run.app"
        if ($traffic.Count -ne 1 -or $traffic[0].percent -ne 100 -or $traffic[0].revisionName -ne $revision -or
            $before.spec.template.metadata.annotations.'run.googleapis.com/cloudsql-instances' -ne $connection -or
            $before.spec.template.spec.serviceAccountName -ne $runtime -or
            $before.status.latestCreatedRevisionName -ne $revision) {
            throw 'Acceptance service does not have a single ready revision on the isolated database.'
        }
        $app = $before.spec.template.spec.containers | Where-Object name -eq 'app'
        $expected = Cloud artifacts docker images describe "$region-docker.pkg.dev/$project/joinpal/web:${Commit}" '--format=value(image_summary.digest)'
        if ($app.image -notlike "*@$expected" -or
            ($app.env | Where-Object name -eq 'DATABASE_URL').valueFrom.secretKeyRef.name -ne $secret) {
            throw 'Acceptance revision does not reference the expected image digest and database secret.'
        }
        $reference = "- HTTPS $target`n- 修訂版 $revision，100% 流量。`n- 映像 $($app.image)`n- Cloud SQL $connection，資料庫 $database。"
        $env:JOINPAL_SMOKE_URL = $target
        $env:JOINPAL_SMOKE_ID_TOKEN = Cloud auth print-identity-token
        $status = 'FAIL'
        & node --test (Join-Path $root 'tests/smoke/deployment.test.mjs') *> (Join-Path $logs 'smoke.log')
        $code = $LASTEXITCODE
        $after = Cloud run services describe $service "--region=$region" '--format=json' | ConvertFrom-Json
        $endingTraffic = @($after.status.traffic | Where-Object { $_.percent -gt 0 })
        if ($after.status.latestReadyRevisionName -ne $revision -or $endingTraffic.Count -ne 1 -or
            $endingTraffic[0].revisionName -ne $revision -or $endingTraffic[0].percent -ne 100) {
            $status = 'BLOCKED'
            throw 'Revision or traffic changed during smoke checks.'
        }
        if ($code -eq 0) { $status = 'PASS' }
    }
    finally {
        Remove-Item Env:JOINPAL_SMOKE_ID_TOKEN, Env:JOINPAL_SMOKE_URL -ErrorAction SilentlyContinue
        @"
# JoinPal SMK-01～03 隔離雲端部署冒煙

- 結果 $status。測試計畫 v1.4。
- run_id $runId。
- Asia/Taipei $($stamp.ToString('yyyy-MM-dd HH:mm:ss zzz'))。
- Git 基線 $Commit。
- GCP $project / $region / $service。
$reference

## 重跑與證據

- deploy/gcp/setup-acceptance.ps1 -Stage Smoke 呼叫既有 node --test tests/smoke/deployment.test.mjs。
- [去敏冒煙輸出](../test-runs/$runId/smoke.log)
"@ | Set-Content -LiteralPath $report -Encoding utf8
        Write-Output "Smoke $status; report $report"
    }
    if ($status -ne 'PASS') { exit 1 }
    return
}

if ($Stage -eq 'CreateSql') {
    $existing = @(Cloud sql instances list "--filter=name=$instance" '--format=value(name)')
    if ($instance -notin $existing) {
        $operation = Invoke-SqlApi Post 'instances' @{
            name = $instance
            region = $region
            databaseVersion = 'MYSQL_8_0'
            rootPassword = (New-Password)
            settings = @{
                edition = 'ENTERPRISE'
                tier = 'db-f1-micro'
                availabilityType = 'ZONAL'
                dataDiskSizeGb = 10
                dataDiskType = 'PD_SSD'
                storageAutoResize = $false
                activationPolicy = 'ALWAYS'
                deletionProtectionEnabled = $true
                ipConfiguration = @{ ipv4Enabled = $true; authorizedNetworks = @() }
                userLabels = @{ purpose = 'final-acceptance' }
                backupConfiguration = @{
                    enabled = $true
                    startTime = '20:00'
                    backupRetentionSettings = @{ retainedBackups = 14; retentionUnit = 'COUNT' }
                }
            }
        }
        Write-Output "Cloud SQL create operation $($operation.name)"
        Wait-SqlOperation $operation
    }
    Cloud sql instances describe $instance '--format=value(name,state,databaseVersion,settings.tier,settings.backupConfiguration.backupRetentionSettings.retainedBackups)'
    return
}

if ($Stage -eq 'PrepareRuntime') {
    $accounts = @(Cloud iam service-accounts list "--filter=email=$runtime" '--format=value(email)')
    if ($runtime -notin $accounts) {
        Cloud iam service-accounts create $runtimeName '--display-name=JoinPal final acceptance runtime' | Out-Null
    }
    $expression = "resource.name == 'projects/$project/instances/$instance' && resource.type == 'sqladmin.googleapis.com/Instance'"
    $condition = "expression=$expression,title=OnlyJoinPalFinalAcceptanceSql"
    Cloud projects add-iam-policy-binding $project "--member=serviceAccount:$runtime" '--role=roles/cloudsql.client' "--condition=$condition" | Out-Null
    Write-Output "Prepared restricted runtime $runtime"
    return
}

if ($Commit -notmatch '^[0-9a-f]{40}$') { throw 'Commit must be a full Git SHA.' }
$registryImage = "$region-docker.pkg.dev/$project/joinpal/web"
$digest = Cloud artifacts docker images describe "${registryImage}:${Commit}" '--format=value(image_summary.digest)'
if ($digest -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Could not resolve the acceptance commit image digest.' }
$projectNumber = Cloud projects describe $project '--format=value(projectNumber)'
if ($projectNumber -notmatch '^\d+$') { throw 'Could not resolve project number.' }
$origin = "https://$service-$projectNumber.$region.run.app"
$instanceState = Cloud sql instances describe $instance '--format=value(state)'
if ($instanceState -ne 'RUNNABLE') { throw 'The dedicated Cloud SQL instance is unavailable.' }

$databases = @(Cloud sql databases list "--instance=$instance" '--format=value(name)')
if ($database -notin $databases) { Cloud sql databases create $database "--instance=$instance" | Out-Null }

$secrets = @(Cloud secrets list "--filter=name:$secret" '--format=value(name)')
if ($secret -notin $secrets) {
    Cloud secrets create $secret '--replication-policy=automatic' '--labels=purpose=final-acceptance' | Out-Null
}
$versions = @(Cloud secrets versions list $secret '--filter=state=ENABLED' '--sort-by=~createTime' '--limit=1' '--format=value(name)')
if ($versions.Count -eq 0 -or $RestoreTarget) {
    $password = New-Password
    $users = @(Cloud sql users list "--instance=$instance" '--format=value(name)')
    if ($databaseUser -in $users) {
        $operation = Invoke-SqlApi Put ("instances/$instance/users?name=$databaseUser&host=%25") @{ password = $password }
    }
    else {
        $operation = Invoke-SqlApi Post "instances/$instance/users" @{ name = $databaseUser; host = '%'; password = $password }
    }
    Wait-SqlOperation $operation
    $url = "mysql+pymysql://${databaseUser}:${password}@localhost/${database}?unix_socket=/cloudsql/$connection"
    # PowerShell pipes text with a newline. Process stdin writes the secret exactly.
    $gcloudCli = (Get-Command gcloud.cmd -ErrorAction Stop).Source
    $processInfo = [Diagnostics.ProcessStartInfo]::new()
    $processInfo.FileName = $env:ComSpec
    $processInfo.Arguments = "/d /c `"`"$gcloudCli`" secrets versions add $secret --data-file=- --project=$project --account=$operator --quiet`""
    $processInfo.RedirectStandardInput = $true
    $processInfo.UseShellExecute = $false
    $processInfo.CreateNoWindow = $true
    $process = [Diagnostics.Process]::Start($processInfo)
    try {
        $process.StandardInput.Write($url)
        $process.StandardInput.Close()
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) { throw 'Secret Manager could not save the dedicated database URL.' }
    }
    finally {
        $process.Dispose()
        Remove-Variable password, url -ErrorAction SilentlyContinue
    }
    $versions = @(Cloud secrets versions list $secret '--filter=state=ENABLED' '--sort-by=~createTime' '--limit=1' '--format=value(name)')
}
$version = $versions[0].Split('/')[-1]
if ($version -notmatch '^\d+$') { throw 'Could not resolve the pinned database secret version.' }
Cloud secrets add-iam-policy-binding $secret "--member=serviceAccount:$runtime" '--role=roles/secretmanager.secretAccessor' '--condition=None' | Out-Null

# Cloud Run ingress remains IAM authenticated. Only the application exposes a service port.
$manifest = @"
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: $service
  labels:
    purpose: final-acceptance
  annotations:
    run.googleapis.com/ingress: all
spec:
  template:
    metadata:
      annotations:
        autoscaling.knative.dev/maxScale: '$PerformanceMaxInstances'$minScaleYaml
        run.googleapis.com/execution-environment: gen2
        run.googleapis.com/cloudsql-instances: $connection
        run.googleapis.com/container-dependencies: '{"app":["mailpit"]}'
    spec:
      serviceAccountName: $runtime
      containerConcurrency: $containerConcurrency
      containers:
        - name: app
          image: $registryImage@$digest
          ports:
            - containerPort: 8080
          env:
            - name: APP_ENV
              value: production
            - name: DEV_TOOLS
              value: 'false'
            - name: COOKIE_SECURE
              value: 'true'
            - name: CLIENT_IP_SOURCE
              value: cloud-run
            - name: FRONTEND_URL
              value: $origin
            - name: ALLOWED_ORIGINS
              value: $origin
            - name: MAIL_TRANSPORT
              value: smtp
            - name: SMTP_HOST
              value: 127.0.0.1
            - name: SMTP_PORT
              value: '1025'
            - name: SMTP_STARTTLS
              value: 'false'
$perfEnvYaml
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: $secret
                  key: '$version'
          resources:
            limits:
              cpu: '$appCpu'
              memory: $appMemory
          startupProbe:
            httpGet:
              path: /api/health
              port: 8080
            periodSeconds: $startupPeriod
            failureThreshold: 35
        - name: mailpit
          image: $mailpit
          resources:
            limits:
              cpu: '1'
              memory: 128Mi
          startupProbe:
            tcpSocket:
              port: 1025
            periodSeconds: 2
            failureThreshold: 15
"@
$manifestPath = [IO.Path]::GetTempFileName()
try {
    Set-Content -LiteralPath $manifestPath -Value $manifest -Encoding utf8
    Cloud run services replace $manifestPath "--region=$region" | Out-Null
}
finally {
    Remove-Item -LiteralPath $manifestPath
}
Cloud run services add-iam-policy-binding $service "--region=$region" "--member=user:$operator" '--role=roles/run.invoker' '--condition=None' | Out-Null
Cloud run services describe $service "--region=$region" '--format=value(metadata.name,status.url,status.latestReadyRevisionName,status.traffic[0].percent)'
