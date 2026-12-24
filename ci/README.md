# CI agent and Jenkins configuration

## Required Jenkins plugins and global configuration

- Pipeline and Pipeline: Stage View
- Credentials Binding
- SonarQube Scanner for Jenkins
- Docker Pipeline (only if your pipeline design uses its steps; this Jenkinsfile uses Docker CLI)
- Configure a SonarQube server in **Manage Jenkins → System** with the exact name `sonarqube`.
- Configure the SonarQube webhook to point to `https://<jenkins-url>/sonarqube-webhook/`.
- Configure the SonarQube scanner installation in **Manage Jenkins → Tools** with the exact name `sonar-scanner`.

## Required agent tools

The selected Jenkins agent must provide:

- Git
- Python 3.10+ (only Python standard library is used by the tests)
- Docker CLI and access to a Docker daemon
- Checkov CLI
- Trivy container image `aquasec/trivy:0.77.0` available to the Docker daemon
- Network access to GitHub, Docker Hub, SonarQube and the image registry

The Docker daemon socket is highly privileged. Prefer an isolated, ephemeral build agent or a rootless/remote builder with narrowly scoped access. Do not expose a shared production host Docker socket to untrusted pull-request jobs.

## Credentials

- `dockerhub-creds`: Jenkins username/password credential; use a Docker Hub access token as the password.
- `github-gitops-creds`: Jenkins username/password credential with only the repository contents permission required for the current manifest update.
- SonarQube authentication is supplied by the configured Jenkins SonarQube server, not hardcoded in the Jenkinsfile.

Never commit credentials, scanner tokens or environment-specific secrets to Git.
