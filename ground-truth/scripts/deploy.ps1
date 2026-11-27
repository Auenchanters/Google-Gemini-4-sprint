# Build from source with Cloud Build and deploy to Cloud Run.
# Target project: geminisprints26blr-3895 (Gemini 4 Sprints BLR-3895).
# Run ./scripts/setup_gcp.ps1 once on a fresh project to enable APIs and IAM roles.
#
# Gemini runs through Vertex AI with no API key: the Cloud Run service account
# authenticates directly via roles/aiplatform.user.
# One model for everything, always with medium thinking (set in src/ground_truth/gemini.py).
param(
    [string]$Project = "geminisprints26blr-3895",
    [string]$Region = "asia-south1",
    [string]$Service = "ground-truth",
    [string]$Model = "gemini-4-neon",
    [int]$MinInstances = 0
)

$ErrorActionPreference = "Stop"

# gemini-4-neon is served only from Vertex AI's "global" location.
$vertex = "GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=$Project,GOOGLE_CLOUD_LOCATION=global"

Write-Host "Deploying '$Service' to Cloud Run in project '$Project' ($Region)..."
gcloud run deploy $Service `
    --project $Project `
    --source . `
    --region $Region `
    --allow-unauthenticated `
    --set-env-vars "$vertex,GT_MODEL=$Model" `
    --memory 512Mi `
    --concurrency 40 `
    --timeout 300 `
    --min-instances $MinInstances

if ($LASTEXITCODE -ne 0) {
    throw "Cloud Run deployment failed with exit code $LASTEXITCODE"
}

$url = (gcloud run services describe $Service --project $Project --region $Region --format "value(status.url)").Trim()
Write-Host "Deployed URL: $url"

Write-Host "Smoke testing $url/healthz ..."
$resp = Invoke-RestMethod -Uri "$url/healthz" -TimeoutSec 30
if ($resp.status -ne "ok") {
    throw "Health check failed: $($resp | ConvertTo-Json -Compress)"
}
Write-Host "Health check OK: $($resp | ConvertTo-Json -Compress)"
