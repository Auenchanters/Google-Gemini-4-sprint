# One-time Google Cloud project setup for Ground Truth on Cloud Run + Vertex AI + Firestore.
# Usage:
#   gcloud auth login                                # sign in with the account owning geminisprints26blr-3895
#   gcloud auth application-default login            # for local Vertex AI calls
#   ./scripts/setup_gcp.ps1                          # enables APIs, Firestore DB, gcloud profile, IAM roles
param(
    [string]$Project = "geminisprints26blr-3895",
    [string]$Region = "asia-south1",
    [string]$ConfigName = "gemini4-sprint-blr"
)

$ErrorActionPreference = "Stop"

Write-Host "Configuring gcloud profile '$ConfigName' for project '$Project' ($Region)..."
$existing = (gcloud config configurations list --format="value(name)") -split "`n"
if ($existing -contains $ConfigName) {
    gcloud config configurations activate $ConfigName
} else {
    gcloud config configurations create $ConfigName
}
gcloud config set project $Project
gcloud config set run/region $Region

Write-Host "Verifying access to project '$Project'..."
$projectNumber = (gcloud projects describe $Project --format="value(projectNumber)").Trim()
if (-not $projectNumber) {
    throw "Cannot access project '$Project'. Run 'gcloud auth login' with the account that owns '$Project'."
}
Write-Host "Project number: $projectNumber"

$apis = @(
    "run.googleapis.com",
    "cloudbuild.googleapis.com",
    "artifactregistry.googleapis.com",
    "aiplatform.googleapis.com",
    "firestore.googleapis.com",
    "serviceusage.googleapis.com"
)
Write-Host "Enabling required Google Cloud APIs..."
gcloud services enable @apis --project $Project

Write-Host "Ensuring default Firestore Native database exists in $Region..."
$prevPref = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$dbCheck = gcloud firestore databases describe --database="(default)" --project $Project --format="value(name)" 2>$null
$dbExists = ($LASTEXITCODE -eq 0 -and $dbCheck)
$ErrorActionPreference = $prevPref
if (-not $dbExists) {
    gcloud firestore databases create --database="(default)" --location=$Region --type=firestore-native --project $Project
}

$sa = "$projectNumber-compute@developer.gserviceaccount.com"
Write-Host "Granting Cloud Run Builder, Cloud Build, Vertex AI, Firestore, and Logging roles to $sa..."
foreach ($role in @("roles/aiplatform.user", "roles/run.builder", "roles/cloudbuild.builds.builder", "roles/datastore.user", "roles/logging.logWriter")) {
    gcloud projects add-iam-policy-binding $Project `
        --member="serviceAccount:$sa" `
        --role=$role `
        --quiet | Out-Null
}

Write-Host "GCP project '$Project' is ready. Deploy next with: ./scripts/deploy.ps1"
