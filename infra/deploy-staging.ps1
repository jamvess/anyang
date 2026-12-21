# Manual deploy of apps/api to Cloud Run api-staging (P6-lite fallback until the merge trigger exists).
# Builds the image with Cloud Build (no local Docker needed), then deploys it.
#
#   powershell -ExecutionPolicy Bypass -File infra\deploy-staging.ps1

$ErrorActionPreference = 'Stop'

$Project = 'anyang-513006'
$Region  = 'asia-southeast1'
$Service = 'api-staging'
$Root    = Split-Path -Parent $PSScriptRoot

# Tag the image with the commit; mark it when the working tree has uncommitted changes.
$Tag = git -C $Root rev-parse --short HEAD
if (git -C $Root status --porcelain) { $Tag = "$Tag-dirty-$(Get-Date -Format yyyyMMddHHmmss)" }
$Image = "$Region-docker.pkg.dev/$Project/anyang/api:$Tag"

function Invoke-Gcloud {
    gcloud @args
    if ($LASTEXITCODE -ne 0) { throw "gcloud $($args[0]) $($args[1]) failed (exit $LASTEXITCODE)" }
}

Write-Host "Building $Image"
Invoke-Gcloud builds submit $Root `
    --project=$Project `
    --region=$Region `
    --config="$Root\infra\cloudbuild-image.yaml" `
    --substitutions="_IMAGE=$Image"

# One instance until the OCR preview leaves process memory (storage-image-store.md §2.5,
# temporary for the demo of 11 Dec); keep it equal to infra/cloudbuild.yaml.
Write-Host "Deploying $Service"
Invoke-Gcloud run deploy $Service `
    --project=$Project `
    --region=$Region `
    --image=$Image `
    --allow-unauthenticated `
    --service-account="api-runtime@$Project.iam.gserviceaccount.com" `
    --min-instances=0 `
    --max-instances=1 `
    --concurrency=40 `
    --timeout=600 `
    --env-vars-file="$Root\infra\env\api-staging.yaml" `
    --set-secrets="SUPABASE_SERVICE_ROLE_KEY=supabase-service-role:latest"

# gcloud prints "Service URL: https://api-staging-<project number>.asia-southeast1.run.app" above.
# status.url is the older random-hash URL of the same service, so it is not printed here.
