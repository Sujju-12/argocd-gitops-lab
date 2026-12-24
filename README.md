# Argo CD GitOps Lab with Jenkins CI and Trivy

A hands-on CI/CD and GitOps lab using Jenkins, Docker, Trivy, Kubernetes and Argo CD. Jenkins builds and scans a container image, publishes the image to Docker Hub, and updates the image tag in a Kubernetes manifest. Argo CD watches the Git repository and reconciles the Kubernetes cluster to the desired state stored in Git.

> **Scope:** This is a learning lab, not a production-ready platform. The Jenkins pipeline assumes a Jenkins agent with Docker CLI/daemon access and configured credentials. The Kubernetes manifests target the default namespace, and the Argo CD Applications must be installed in the argocd namespace.

## Architecture and delivery flow

```text
Developer pushes application / pipeline change
                 |
                 v
             GitHub repo
                 |
           Webhook trigger
                 |
                 v
             Jenkins CI
                 |
          Checkout source
                 |
          Validate app files
                 |
          Build Docker image
          tag = short Git SHA
                 |
          Trivy security scan
          HIGH / CRITICAL
                 |
          Scan gate passes?
             /       \
           no         yes
           |           |
        Fail job    Push image
                    to Docker Hub
                         |
                  Update GitOps manifest
                         |
                    Git commit/push
                         |
                  GitHub desired state
                         |
                  Argo CD watches Git
                         |
                  Automated sync
                         |
                  Kubernetes rollout
                         |
                  Readiness / liveness
                    health checks
```

## Components

| Component | Responsibility |
|---|---|
| GitHub | Source code and desired Kubernetes state |
| Jenkins | CI pipeline orchestration |
| Docker | Container image build |
| Trivy | Container vulnerability scan |
| Docker Hub | Container image registry |
| Kubernetes | Runs the application workloads |
| Argo CD | GitOps reconciliation from Git to Kubernetes |

## Repository layout

```text
.
├── Jenkinsfile
├── app/
│   ├── Dockerfile
│   └── index.html
├── apps/
│   ├── nginx/
│   │   ├── deployment.yaml
│   │   └── service.yaml
│   └── hello-service/
│       ├── deployment.yaml
│       └── service.yaml
├── hello-service-application.yaml
├── nginx-application.yaml
└── services/
    └── hello-service/
        ├── Dockerfile
        └── app.py
```

## Jenkins pipeline

The root Jenkinsfile contains these stages:

1. **Checkout:** checks out the repository and derives a short Git SHA image tag.
2. **Validate Application:** checks that the required application and Kubernetes files exist.
3. **Build Docker Image:** builds the image srujan12/jenkins-gitops-app tagged with the short Git SHA.
4. **Trivy Security Scan:** scans HIGH and CRITICAL vulnerabilities and fails the pipeline when the scan command returns a non-zero status.
5. **Push to Docker Hub:** authenticates using Jenkins credentials and pushes the image only after the scan passes.
6. **Update GitOps Manifest:** updates the Nginx Deployment image reference and pushes the manifest change to the Git repository.

### Jenkins prerequisites

Configure these Jenkins credentials:

| Credential ID | Type | Purpose |
|---|---|---|
| dockerhub-creds | Username with password | Docker Hub username and access token |
| github-gitops-creds | Username with password | GitHub username and fine-grained token with permission to push to this repository |

The Jenkins agent needs:
- Git and Docker CLI installed.
- Access to a Docker daemon.
- Permission to run Docker commands.
- Network access to GitHub, Docker Hub and the Trivy image registry.
- Permission to execute the pipeline and use the two credentials.

Do not put registry tokens or GitHub tokens in the Jenkinsfile. Use Jenkins Credentials and limit the token permissions. Docker socket access gives the pipeline powerful control over the Docker host; isolate and protect the Jenkins agent accordingly.

### Webhook

Configure a GitHub webhook to notify Jenkins on push events, using the Jenkins endpoint required by your installed GitHub integration plugin. Verify the webhook delivery and Jenkins job trigger in your own environment.

**Loop protection:** This pipeline pushes a commit back to the same repository. The Jenkinsfile marks manifest updates with the commit prefix `chore(gitops): update nginx image` and skips the build stages when a webhook starts from one of those Jenkins-generated commits. Verify this behavior with your Jenkins GitHub webhook configuration. For stronger separation of duties, use a dedicated GitOps repository and a separate promotion job.

## Argo CD setup

Install Argo CD into a Kubernetes cluster (for example, a local Kind cluster) and make sure the CRDs and controllers are healthy.

Apply the two Application resources:

```bash
kubectl apply -f hello-service-application.yaml
kubectl apply -f nginx-application.yaml
```

Both Applications point to this Git repository's main branch and their respective manifest directories:
- apps/hello-service
- apps/nginx

The Applications use automated sync with pruning and self-healing. This means Git is the desired-state source: manual changes made directly to managed Kubernetes resources can be reverted by Argo CD, and resources removed from Git can be pruned from the cluster.

Check Argo CD and application status:

```bash
kubectl get pods -n argocd
kubectl get applications -n argocd
kubectl get applications -n argocd -o wide
kubectl get deployments,services -n default
kubectl get pods -n default -o wide
```

If the Argo CD CLI is installed:

```bash
argocd app list
argocd app get nginx
argocd app get hello-service
```

## Verify the workloads

Check rollout status:

```bash
kubectl rollout status deployment/nginx -n default
kubectl rollout status deployment/hello-service -n default
```

Check the Nginx NodePort service:

```bash
kubectl get svc nginx-service -n default
```

The service uses NodePort 30080. The exact way to reach it depends on your Kubernetes environment and Kind port mappings. For a local test, port-forwarding is straightforward:

```bash
kubectl port-forward svc/nginx-service 8080:80 -n default
```

Then open http://localhost:8080.

Test hello-service through port-forwarding:

```bash
kubectl port-forward svc/hello-service 8081:80 -n default
curl http://localhost:8081/
```

## Important security and reliability notes

- Trivy is configured to fail the pipeline on HIGH and CRITICAL findings. This is a strict learning-lab gate; in a company, tune severity, exceptions, fixability, baselines and exception expiry to avoid unreviewed blanket suppression.
- The current pipeline scans the image before pushing. Keep scan reports as build artifacts and review findings rather than treating a passing scan as proof of zero risk.
- The Docker image tag is based on the Git commit SHA, which is more traceable than using latest.
- The Kubernetes manifests include resource requests/limits and probes.
- The Nginx service is a NodePort for local lab access. For production, use an ingress or load balancer with TLS and an approved network exposure model.
- Use a dedicated GitOps repository and a pull-request-based promotion flow for stronger separation of duties.
- Pin base image versions/digests and update them through a reviewed dependency process. The current Dockerfile uses the Alpine Nginx tag and is intended for learning.
- Add admission policies, image signature verification, RBAC, network policies, secrets management and cluster monitoring before describing this as production-grade.

## Troubleshooting checklist

| Symptom | First checks |
|---|---|
| Jenkins cannot run Docker | Agent Docker daemon access, socket permissions, Docker CLI |
| Trivy scan fails | Scan report, severity findings, registry/base-image availability |
| Docker push denied | Docker Hub credential ID, token scope, repository ownership |
| GitOps push denied | GitHub token permissions, branch protection, credentials ID |
| Argo CD does not update | Application source URL/path/revision, repo connectivity, sync status |
| ImagePullBackOff | Image name/tag, registry visibility, pull credentials |
| Pods not Ready | Container logs, probes, resource limits and events |
| Manifest changes revert | Argo CD self-heal and Git desired state |

## Interview explanation

"I built a CI and GitOps workflow using Jenkins, Docker, Trivy, GitHub, Kubernetes and Argo CD. When code is pushed, Jenkins checks out the repository, builds a Docker image tagged with the Git commit SHA, and scans it for HIGH and CRITICAL vulnerabilities using Trivy. If the scan passes, Jenkins pushes the image to Docker Hub and updates the Kubernetes Deployment manifest in Git with the new image tag. Argo CD monitors the Git repository and automatically synchronizes the desired state to Kubernetes. I verify the deployment using rollout status, pod health and service access."

Be prepared to explain:
1. CI versus CD and why GitOps uses Git as the desired-state source.
2. How Jenkins credentials are protected.
3. Why image tags use commit SHAs instead of latest.
4. What Trivy scans and how the failure gate behaves.
5. How Argo CD detects and reconciles manifest changes.
6. What automated sync, prune and self-heal mean.
7. How Kubernetes rolling updates, readiness and liveness probes work.
8. How you would prevent Jenkins manifest commits from triggering unnecessary rebuilds.
9. How you would harden the pipeline and cluster for production.


## Enterprise CI hardening (Phase 1)

The `feature/enterprise-ci-hardening` branch introduces the first set of CI controls:

- Python standard-library contract tests validate the static site and Dockerfile.
- YAML linting validates Kubernetes manifests and Argo CD Application definitions.
- SonarQube analysis and a blocking quality-gate stage are included.
- Checkov scans Kubernetes manifests for configuration and policy risks.
- Trivy scans Kubernetes configuration and the built container image for HIGH and CRITICAL findings.
- JSON scan reports are archived by Jenkins.
- Pipeline execution has a timeout, build retention and concurrency control.

### Jenkins setup required before running this branch

Read [ci/README.md](ci/README.md) and configure the Jenkins agent and plugins first. In particular, the Jenkins global SonarQube server name must be `sonarqube`, the scanner tool name must be `sonar-scanner`, and the SonarQube webhook must target `/sonarqube-webhook/`.

The Jenkins agent must have Python 3, yamllint, Checkov, Docker CLI and daemon access. The Docker daemon socket is privileged; use an isolated or ephemeral agent and do not run untrusted pull-request code on an agent with a shared host socket.

### Security gate behavior

The pipeline blocks image publishing when the configured SonarQube quality gate, Checkov scan, Trivy configuration scan, or Trivy image scan fails. HIGH and CRITICAL are the initial Trivy thresholds for this lab; a real organization should define risk-based severity thresholds, reviewed exceptions, owners and expiry dates.

### Current scope and remaining work

This phase still uses a Jenkins-generated commit to update the manifest in the same repository. The next GitOps maturity step is a separate configuration repository and pull-request-based environment promotion. This branch has not been executed on the user's Jenkins instance, so plugin names, tool installations, scanner output and policy findings must be verified in the target environment before treating the pipeline as operational.
