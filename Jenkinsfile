pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '10'))
    }

    environment {
        DOCKER_IMAGE = 'srujan12/jenkins-gitops-app'
        TRIVY_IMAGE = 'aquasec/trivy:0.77.0'
        SKIP_PIPELINE = 'false'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    def commitSubject = sh(
                        script: 'git log -1 --pretty=%s',
                        returnStdout: true
                    ).trim()

                    if (commitSubject.startsWith('chore(gitops): update nginx image')) {
                        env.SKIP_PIPELINE = 'true'
                        currentBuild.result = 'NOT_BUILT'
                        echo 'Skipping Jenkins-generated GitOps manifest commit.'
                    }

                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short=7 HEAD',
                        returnStdout: true
                    ).trim()
                    echo "Build image tag: ${env.IMAGE_TAG}"
                }
            }
        }

        stage('Unit and Contract Tests') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                sh '''
                    set -eu
                    python3 --version
                    python3 -m unittest discover -s tests -v
                '''
            }
        }

        stage('YAML and Kubernetes Manifest Validation') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                sh '''
                    set -eu
                    command -v yamllint >/dev/null 2>&1 || {
                        echo "yamllint is required on the Jenkins agent."
                        exit 1
                    }
                    yamllint -c .yamllint apps hello-service-application.yaml nginx-application.yaml
                '''
            }
        }

        stage('SonarQube Analysis') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                script {
                    def scannerHome = tool 'sonar-scanner'
                    withSonarQubeEnv('sonarqube') {
                        sh """
                            "${scannerHome}/bin/sonar-scanner" -Dsonar.projectVersion=${IMAGE_TAG}
                        """
                    }
                }
            }
        }

        stage('SonarQube Quality Gate') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Checkov Kubernetes Configuration Scan') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                sh '''
                    set -eu
                    command -v checkov >/dev/null 2>&1 || {
                        echo "Checkov is required on the Jenkins agent."
                        exit 1
                    }
                    checkov --directory apps --framework kubernetes \
                      --output cli --output json --output-file-path console,checkov-report.json
                '''
            }
        }

        stage('Build Docker Image') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                sh '''
                    set -eu
                    docker build --pull -t "$DOCKER_IMAGE:$IMAGE_TAG" ./app
                '''
            }
        }

        stage('Trivy Filesystem and Image Scan') {
            when { expression { env.SKIP_PIPELINE != 'true' } }
            steps {
                sh '''
                    set -eu
                    mkdir -p reports

                    docker run --rm \
                      -v "$WORKSPACE:/work" -w /work \
                      "$TRIVY_IMAGE" config \
                      --severity HIGH,CRITICAL \
                      --exit-code 1 \
                      --format json \
                      --output reports/trivy-config-report.json \
                      apps

                    set +e
                    docker run --rm \
                      -v /var/run/docker.sock:/var/run/docker.sock \
                      -v "$WORKSPACE:/work" -w /work \
                      "$TRIVY_IMAGE" image \
                      --timeout 10m \
                      --scanners vuln \
                      --severity HIGH,CRITICAL \
                      --format json \
                      --output reports/trivy-image-report.json \
                      --exit-code 1 \
                      "$DOCKER_IMAGE:$IMAGE_TAG"
                    SCAN_STATUS=$?
                    set -e

                    test -s reports/trivy-image-report.json || {
                        echo "Trivy image report was not generated."
                        exit 1
                    }

                    if [ "$SCAN_STATUS" -ne 0 ]; then
                        echo "Trivy image security gate failed; publishing is blocked."
                        exit "$SCAN_STATUS"
                    fi
                '''
            }
        }

        stage('Push Image') {
            when {
                expression {
                    env.SKIP_PIPELINE != 'true' &&
                    (env.BRANCH_NAME == 'main' || env.GIT_BRANCH == 'origin/main' || env.GIT_BRANCH == 'main')
                }
            }
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-creds',
                        usernameVariable: 'DOCKERHUB_USER',
                        passwordVariable: 'DOCKERHUB_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x
                        set -eu
                        echo "$DOCKERHUB_TOKEN" | docker login \
                          -u "$DOCKERHUB_USER" --password-stdin
                        trap 'docker logout >/dev/null 2>&1 || true' EXIT
                        docker push "$DOCKER_IMAGE:$IMAGE_TAG"
                    '''
                }
            }
        }

        stage('Update GitOps Manifest') {
            when {
                expression {
                    env.SKIP_PIPELINE != 'true' &&
                    (env.BRANCH_NAME == 'main' || env.GIT_BRANCH == 'origin/main' || env.GIT_BRANCH == 'main')
                }
            }
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'github-gitops-creds',
                        usernameVariable: 'GIT_USERNAME',
                        passwordVariable: 'GIT_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x
                        set -eu
                        git fetch origin main
                        git checkout -B main origin/main

                        sed -i -E \
                          "s|(^[[:space:]]*image: ).*|\\1$DOCKER_IMAGE:$IMAGE_TAG|" \
                          apps/nginx/deployment.yaml

                        if git diff --quiet -- apps/nginx/deployment.yaml; then
                            echo "Manifest already has this image tag."
                            exit 0
                        fi

                        git config user.name "Jenkins CI"
                        git config user.email "jenkins-ci@example.com"
                        git add apps/nginx/deployment.yaml
                        git commit -m "chore(gitops): update nginx image to $IMAGE_TAG"

                        ASKPASS="$WORKSPACE/.git-askpass.sh"
                        cat > "$ASKPASS" <<'EOF'
#!/bin/sh
case "$1" in
    *Username*) printf '%s\\n' "$GIT_USERNAME" ;;
    *Password*) printf '%s\\n' "$GIT_TOKEN" ;;
esac
EOF
                        chmod 700 "$ASKPASS"
                        export GIT_ASKPASS="$ASKPASS"
                        export GIT_TERMINAL_PROMPT=0
                        trap 'rm -f "$ASKPASS"' EXIT
                        git push origin HEAD:main
                    '''
                }
            }
        }
    }

    post {
        success {
            echo "CI pipeline completed. Image: ${env.DOCKER_IMAGE}:${env.IMAGE_TAG}"
        }
        failure {
            echo 'Pipeline failed. Review the stage logs and archived reports.'
        }
        always {
            archiveArtifacts(
                artifacts: 'reports/*.json,checkov-report.json',
                allowEmptyArchive: true,
                fingerprint: true
            )
            echo 'Jenkins pipeline execution completed.'
        }
    }
}