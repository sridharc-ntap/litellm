# LiteLLM CI/CD, Testing, and GitOps Strategy

This repository folder (`litellm`) holds the automated test suite, CI/CD pipeline (`Jenkinsfile`), and helper automation scripts for validating and deploying upstream LiteLLM releases (`ghcr.io/berriai/litellm`) and organizational configurations.

---

## Architecture & Workflow Summary

```
[ Developer Push / PR ] ──► [ Jenkins CI: Direct In-Cluster API Tests ] ──► [ GitHub Commit Status ]
                                                                                   │
                                                                        (Merge to master / Dev)
                                                                                   ▼
                                                                    [ Tagging & Automated Staging PR ]
                                                                                   │
                                                                    (Auto-merge & Staging Soaking)
                                                                                   │
                                                                                   ▼
                                                                    [ PROD PR: Manual Approval Required ]
```

### 1. Feature Branch & Pull Request Validation
- **Triggers**: When developers push to feature branches or open/update Pull Requests.
- **Actions**:
  - Jenkins provisions a Python 3.12 container agent alongside the JNLP inbound agent (using Java 21 to match the Jenkins controller).
  - Updates GitHub commit status to `pending`.
  - Executes real integration/unit tests (`unittest discover`) against the direct in-cluster LiteLLM gateway service:
    `http://dev-litellm-gateway.litellm-dev.svc.cluster.local:4000` (bypassing external Ingress/WAF cookie challenges).
  - Reports `success` or `failure` back to GitHub commit status checks.

### 2. Dev-to-Master Promotion
- When code or test updates are merged to the `dev` branch, Jenkins automatically opens a Pull Request to promote `dev` into `master`.

### 3. Release Tagging & Staging Deployment (`master` branch)
- When a release or tested build runs on `master`:
  - An interactive prompt asks the release engineer to select the validated GHCR LiteLLM image tag (e.g. `v1.112.0`).
  - Jenkins creates a matching Git release tag (`v1.0.X`) across both repositories.
  - Automatically updates `deploy/helm/litellm/values/values-gcp-staging.yaml` in the GitOps repository (`sridharac-ntap/gitops`).
  - Automatically opens, approves, and merges the Staging PR so staging deployments update immediately.

### 4. Production Deployment with Staging Soaking Period & Manual Approval
- After staging deployment and soaking:
  - Jenkins automatically updates `deploy/helm/litellm/values/values-gcp-prod.yaml` and Argo CD `deploy/helm/litellm/applications/prod.yaml`.
  - Opens a Production Pull Request (`PROD approval required: LiteLLM v1.112.0`).
  - **Human Review & Approval**: Requires explicit human sign-off/merge, adhering to industry-standard change management and soaking periods before production rollout.

---

## Test Suite (`tests/`)

- **`test_llm_apis.py`**:
  - `/chat/completions`: Sends test payloads directly to the in-cluster LiteLLM proxy gateway to verify OpenAI-compatible chat completion responses, token usage, and system/user message handling with robust JSON response logging.

## Helper Scripts (`scripts/`)
- **`github_pr.py`**: Standard library-based GitHub API client for managing commit statuses, PR creation, review approvals, and automated merging.
- **`promote_gitops_values.py`**: YAML regex updater for safely bumping Helm chart image tags and Argo CD `targetRevision` fields.
