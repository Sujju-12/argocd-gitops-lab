
pipeline {
    agent any

    environment {
        DOCKER_IMAGE = 'srujan12/jenkins-gitops-app'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Validate Application') {
            steps {
                sh '''
                    set -e

                    echo "Validating application files..."

                    test -f app/index.html
                    test -f app/Dockerfile

                    echo "Application files verified successfully."
                '''
            }
        }

        stage('Build Docker Image') {
            steps {
                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short=7 HEAD',
                        returnStdout: true
                    ).trim()

                    echo "Building image: ${DOCKER_IMAGE}:${IMAGE_TAG}"

                    sh '''
                        set -e

                        docker build \
                          -t ${DOCKER_IMAGE}:${IMAGE_TAG} \
                          ./app
                    '''
                }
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
    }

    post {
        success {
            echo "Docker image pushed successfully!"
            echo "Image: ${DOCKER_IMAGE}:${IMAGE_TAG}"
        }

        failure {
            echo "Pipeline failed. Check the stage logs."
        }

        always {
            echo "Jenkins pipeline execution completed."
        }
    }
}
