## Azure Deployment Plan

Status: Ready for Validation

### 1) Analyze workspace
- Mode: MODIFY existing Streamlit app.
- Existing app entrypoint: `app.py`.
- Existing runtime dependencies: `requirements.txt`.

### 2) Requirements and assumptions
- Goal: Make app Azure-ready (no production deployment executed in this task).
- Preferred hosting model: containerized deployment on Azure Container Apps.
- Keep current Streamlit Cloud flow intact while adding Azure artifacts.

### 3) Codebase scan summary
- No Azure artifacts currently present (`azure.yaml`, `infra/`, Dockerfile missing).
- App binds to Streamlit default; container runtime needs explicit host/port.

### 4) Recipe selected
- AZD + Bicep + Docker (containerized Python app).

### 5) Architecture plan
- Build container image from repo root Dockerfile.
- Provision Azure Container Registry + Log Analytics + Container Apps Environment.
- Use AZD service host `containerapp`.

### 6) Planned artifacts
- `Dockerfile`
- `.dockerignore`
- `azure.yaml`
- `infra/main.bicep`
- `infra/main.parameters.json`
- `AZURE-DEPLOY.md`

### 7) Execution notes
- No secrets or credentials committed.
- Deployment commands documented but not executed.

### 8) Completed preparation
- Added Docker runtime for Streamlit (`Dockerfile`, `.dockerignore`).
- Added AZD project config (`azure.yaml`).
- Added infrastructure template (`infra/main.bicep`, `infra/main.parameters.json`).
- Added deployment guide (`AZURE-DEPLOY.md`) and README link.
