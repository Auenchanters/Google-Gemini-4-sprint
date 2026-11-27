# Build from source with Cloud Build and deploy to Cloud Run.
# Target project: geminisprints26blr-3895 (Gemini 4 Sprints BLR-3895).
# Run ./scripts/setup_gcp.ps1 once on a fresh project to enable APIs, Firestore, and IAM roles.
#
# Gemini runs through Vertex AI with no API key: the Cloud Run service account
# authenticates directly via roles/aiplatform.user.
# One model for everything, always with medium thinking (set in src/ground_truth/gemini.py).
param(
    [string]$Project = "geminisprints26blr-3895",
    [string]$Region = "asia-south1",
    [string]$Service = "ground-truth",
    [string]$Model = "gemini-4-neon",
    [string]$Store = "firestore",
    [int]$MinInstances = 0
)

$ErrorActionPreference = "Stop"

# gemini-4-neon is served only from Vertex AI's "global" location.
$envVars = @(
    "GOOGLE_GENAI_USE_VERTEXAI=true",
    "GOOGLE_CLOUD_PROJECT=$Project",
    "GOOGLE_CLOUD_LOCATION=global",
    "GT_MODEL=$Model",
    "GT_STORE=$Store",
    "GT_GEMINI_TIMEOUT_S=120",
    "GT_TRUST_PROXY_HEADERS=true"
) -join ","

Write-Host "Deploying '$Service' to Cloud Run in project '$Project' ($Region) with GT_STORE=$Store..."
gcloud run deploy $Service `
    --project $Project `
    --source . `
    --region $Region `
    --allow-unauthenticated `
    --set-env-vars $envVars `
    --memory 512Mi `
    --concurrency 40 `
    --timeout 300 `
    --no-cpu-throttling `
    --min-instances $MinInstances `
    --quiet

if ($LASTEXITCODE -ne 0) {
    throw "Cloud Run deployment failed with exit code $LASTEXITCODE"
}

$url = (gcloud run services describe $Service --project $Project --region $Region --format "value(status.url)").Trim()
Write-Host "Deployed URL: $url"

# Google Front End reserves /healthz at the Cloud Run edge; probe /readyz and / instead.
Write-Host "Smoke testing $url/readyz and $url/ ..."
$rz = Invoke-RestMethod -Uri "$url/readyz" -TimeoutSec 30
if ($rz.status -ne "ready") {
    throw "Readiness check failed: $($rz | ConvertTo-Json -Compress)"
}
if ($Store -eq "firestore" -and $rz.store -ne "FirestoreCaseStore") {
    throw "Expected FirestoreCaseStore on Cloud Run, got: $($rz | ConvertTo-Json -Compress)"
}
$idx = Invoke-WebRequest -Uri "$url/" -TimeoutSec 30 -UseBasicParsing
if ($idx.StatusCode -ne 200) {
    throw "Index check failed with HTTP $($idx.StatusCode)"
}
Write-Host "Readiness check OK: $($rz | ConvertTo-Json -Compress)"
Write-Host "Index check OK: HTTP $($idx.StatusCode) ($($idx.RawContentLength) bytes)"
