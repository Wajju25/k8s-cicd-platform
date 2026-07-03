# k8s-cicd-platform

An end-to-end CI/CD reference platform that takes a containerized microservice from commit to Kubernetes deployment on Amazon EKS. It demonstrates two delivery models side by side — a Jenkins declarative pipeline with a shared library, and GitHub Actions with OIDC-federated AWS access — plus a GitOps alternative built on ArgoCD, all deploying the same Helm chart.

The deployable workload is a small but real FastAPI service (an orders API with health, readiness, and version endpoints) so every pipeline stage runs against genuine code, tests, and a hardened container image.

## Pipeline Architecture

```mermaid
flowchart LR
    subgraph CI
        A[Commit / PR] --> B[Lint - ruff, helm lint]
        B --> C[Unit tests - pytest]
        C --> D[Docker build - multi-stage]
        D --> E[Trivy scan - image + config]
    end
    subgraph CD
        E --> F[Push to Amazon ECR - immutable SHA tag]
        F --> G[Helm upgrade - EKS dev]
        G --> H[Smoke test - /healthz]
        H --> I[Helm upgrade - EKS staging]
        I --> J{Manual approval}
        J --> K[Helm upgrade - EKS prod]
    end
```

Both pipelines follow the same contract:

1. Every commit produces one immutable image tagged with the short git SHA
2. The image is scanned before it is pushed anywhere
3. The exact same image digest is promoted through dev, staging, and prod — environments differ only by Helm values overlays
4. Every deploy is atomic; Helm rolls back automatically if the rollout never becomes healthy

## Repository Layout

```
├── app/                     # FastAPI orders service (Python 3.12, typed)
│   ├── orders_api/          # Application package
│   ├── tests/               # Pytest suite
│   └── Dockerfile           # Multi-stage, non-root, healthcheck
├── charts/microservice/     # Helm chart with dev/staging/prod overlays
├── jenkins/
│   ├── Jenkinsfile          # Declarative pipeline
│   ├── vars/                # Shared library steps (buildAndPush, deployHelm, notifySlack)
│   └── src/org/cicd/        # Shared library classes (PipelineUtils)
├── .github/workflows/
│   ├── ci.yml               # PR pipeline: lint, test, build, scan
│   └── cd.yml               # Main pipeline: push to ECR, deploy dev → staging → prod
├── gitops/argocd/           # ArgoCD Application manifests (pull-based alternative)
└── Makefile                 # Local developer entry points
```

## Branching and Promotion Strategy

Trunk-based development with environment promotion rather than long-lived environment branches:

| Step | Trigger | Result |
|---|---|---|
| Feature branch → PR | `ci.yml` | Lint, tests, image build, Trivy scans — no artifacts published |
| Merge to `main` | `cd.yml` / Jenkins | Image built once, scanned, pushed to ECR, deployed to **dev** |
| Dev smoke test passes | Automatic | Same image promoted to **staging** |
| Approval | Protected `production` environment (GitHub) or `input` gate (Jenkins) | Same image promoted to **prod** |

Promotion moves an already-built, already-scanned image by tag — environments never rebuild. Configuration differences live entirely in `values-dev.yaml`, `values-staging.yaml`, and `values-prod.yaml`.

## Rollback Strategy

Rollback is designed in layers, fastest first:

- **Automatic** — every deploy runs `helm upgrade --atomic --wait`, so a rollout that never becomes healthy (failing readiness probes, crash loops) reverts to the previous release without operator action
- **One command** — `helm rollback orders-api <revision> --namespace orders-prod` restores any of the last 10 recorded releases (`--history-max 10`)
- **Redeploy a known-good tag** — because image tags are immutable git SHAs, rerunning the deploy job with a previous tag is deterministic
- **GitOps model** — `git revert` the values bump (or `argocd app rollback`); ArgoCD reconciles the cluster back to the last good state

The `revisionHistoryLimit` on the Deployment and Helm release history are both retained, so Kubernetes-level (`kubectl rollout undo`) and Helm-level rollbacks stay available.

## Security Controls

| Stage | Control |
|---|---|
| Source | Ruff linting; PRs required into `main` |
| Build | Multi-stage Dockerfile; slim base; pinned dependencies; no build tools in the runtime layer |
| Scan | Trivy image scan blocks HIGH/CRITICAL vulnerabilities before push; Trivy config scan checks the Dockerfile and chart for misconfigurations |
| Registry | Amazon ECR with immutable SHA tags |
| Cloud auth | GitHub Actions assumes short-lived IAM roles via OIDC federation — no long-lived AWS keys in CI; Jenkins agents use instance profiles |
| Pod runtime | Non-root user (uid 10001), read-only root filesystem, all capabilities dropped, `RuntimeDefault` seccomp, no privilege escalation |
| AWS access from pods | IRSA — the service account is annotated with an IAM role, so the app never handles static credentials |
| Promotion | Protected environments (GitHub) and a submitter-restricted `input` gate (Jenkins) for production |

## The Two Pipelines

### Jenkins (`jenkins/Jenkinsfile`)

A declarative pipeline backed by a shared library in `jenkins/vars` and `jenkins/src`. Stages: checkout → parallel static checks (ruff, helm lint) → unit tests with JUnit reporting → docker build → Trivy scan → push to ECR → deploy dev → smoke test → deploy staging → manual approval (restricted to `release-managers`, 24-hour timeout) → deploy prod. Slack notifications fire on approval requests and terminal build states.

Register the library in Jenkins as a Global Trusted Pipeline Library named `cicd-shared-lib` with library path `jenkins/`.

### GitHub Actions (`.github/workflows`)

`ci.yml` runs on pull requests: lint, tests with coverage, chart lint/render against all three overlays, image build, and both Trivy scans. `cd.yml` runs on `main`: it builds and scans once, pushes to ECR, then walks the image through `dev`, `staging`, and `production` environment-protected jobs. All AWS access uses `aws-actions/configure-aws-credentials` with OIDC role assumption.

Required repository configuration for `cd.yml`:

| Name | Type | Purpose |
|---|---|---|
| `AWS_ACCOUNT_ID` | variable | ECR registry account |
| `AWS_REGION` | variable | Deployment region |
| `AWS_CI_ROLE_ARN` | secret | IAM role for ECR push (OIDC trust) |
| `AWS_DEPLOY_ROLE_ARN` | secret | IAM role for EKS deploys (OIDC trust) |

### GitOps Alternative (`gitops/argocd`)

In the pull-based model, CI stops after pushing the image and opening a PR that bumps `image.tag` in the values overlay. ArgoCD reconciles the cluster to the repository: the dev Application auto-syncs with pruning and self-heal, while production has no automated sync policy — a manual sync in ArgoCD is the approval gate. Pipelines never hold cluster credentials in this model.

## Local Development

Prerequisites: Python 3.12, Docker, and optionally Helm 3 and Trivy.

```bash
make install        # create a virtualenv and install dependencies
make test           # run the pytest suite with coverage
make lint           # ruff check + format verification
make run            # serve on http://127.0.0.1:8000 with hot reload
make docker-build   # build the production image
make helm-lint      # validate the chart against all overlays
```

Try the API:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/orders \
  -H 'Content-Type: application/json' \
  -d '{"customer": "Ada Lovelace", "item": "SKU-1042", "quantity": 3}'

curl -s http://127.0.0.1:8000/api/v1/orders
curl -s http://127.0.0.1:8000/healthz
```

Interactive API docs are served at `/docs`.

## Adapting This Repository

Account IDs, role ARNs, cluster names, and hostnames throughout the repository (`123456789012`, `platform-nonprod`, `orders.example.com`, and similar) are placeholders. Replace them with real values in `charts/microservice/values*.yaml`, the Jenkinsfile `environment` block, the GitHub repository variables and secrets, and the ArgoCD manifests.

## License

MIT — see [LICENSE](LICENSE).
