pipeline {
    agent any

    environment {
        DOCKER_IMAGE = 'srujan12/jenkins-gitops-app'
        TRIVY_IMAGE = 'aquasec/trivy:0.77.0'

        
    }
options {
    disableConcurrentBuilds()
    timestamps()
}

    stages {

        stage('Checkout') {
            steps {
                checkout scm

                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short=7 HEAD',
                        returnStdout: true
                    ).trim()

                    echo "Build Image Tag: ${IMAGE_TAG}"
                }
            }
        }

        stage('Validate Application') {
            steps {
                sh '''
                    set -e

                    test -f app/index.html
                    test -f app/Dockerfile
                    test -f apps/nginx/deployment.yaml

                    echo "Application files verified."
                '''
            }
        }

      stage('Build Docker Image') {
            steps {
                sh '''
                    set -e

                    echo "Building Docker image..."

                    docker build \
                      -t ${DOCKER_IMAGE}:${IMAGE_TAG} \
                      ./app
                '''
            }
        }

        stage('Trivy Security Scan') {
            steps {
                sh '''
                    set -e

                    REPORT_FILE="trivy-report-${IMAGE_TAG}.json"

                    echo "Scanning ${DOCKER_IMAGE}:${IMAGE_TAG}"
                    echo "Generating report: ${REPORT_FILE}"

                    set +e

                    docker run --rm \
                      -v /var/run/docker.sock:/var/run/docker.sock \
                      ${TRIVY_IMAGE} \
                      image \
                      --timeout 10m \
                      --scanners vuln \
                      --severity HIGH,CRITICAL \
                      --format json \
                      --output /dev/stdout \
                      --exit-code 1 \
                      ${DOCKER_IMAGE}:${IMAGE_TAG} \
                      > "$REPORT_FILE"

                    SCAN_STATUS=$?

                    set -e

                    if [ ! -s "$REPORT_FILE" ]; then
                        echo "Trivy report generation failed."
                        exit 1
                    fi

                    echo "Trivy report generated: $REPORT_FILE"

                    if [ "$SCAN_STATUS" -ne 0 ]; then
                        echo "Security gate failed."
                        echo "Docker Hub publishing blocked."
                        exit "$SCAN_STATUS"
                    fi

                    echo "Trivy security scan passed."
                '''
            }
        }

        stage('Push to Docker Hub') {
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
                        set -e

                        echo "$DOCKERHUB_TOKEN" | docker login \
                          -u "$DOCKERHUB_USER" \
                          --password-stdin

                        trap 'docker logout >/dev/null 2>&1 || true' EXIT

                        docker push ${DOCKER_IMAGE}:${IMAGE_TAG}
                    '''
                }
            }
        }

        stage('Update GitOps Manifest') {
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
                        set -e

                        git fetch origin main
                        git checkout -B main origin/main

                        sed -i -E \
                          "s|(^[[:space:]]*image: ).*|\\1${DOCKER_IMAGE}:${IMAGE_TAG}|" \
                          apps/nginx/deployment.yaml

                        if git diff --quiet -- apps/nginx/deployment.yaml; then
                            echo "Manifest already has this image tag."
                            exit 0
                        fi

                        git config user.name "Jenkins CI"
                        git config user.email "jenkins-ci@example.com"

                        git add apps/nginx/deployment.yaml
                        git commit -m "Update nginx image to ${IMAGE_TAG}"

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

                        echo "GitOps manifest pushed successfully."
                    '''
                }
            }
        }
    }

    post {
        success {
            echo "CI/CD pipeline completed successfully."
            echo "Image: ${DOCKER_IMAGE}:${IMAGE_TAG}"
        }

        failure {
            echo "Pipeline failed. Check Console Output."
        }

        always {
            archiveArtifacts(
                artifacts: 'trivy-report-*.json',
                allowEmptyArchive: true,
                fingerprint: true
            )

            echo "Jenkins pipeline execution completed."
        }
    }
}
