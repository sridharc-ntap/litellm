def podTemplateYaml = '''
apiVersion: v1
kind: Pod
metadata:
  labels:
    jenkins/label: litellm-ci
spec:
  serviceAccountName: jenkins-agent
  containers:
    - name: jnlp
      image: jenkins/inbound-agent:latest-jdk21
      tty: true
    - name: python
      image: python:3.12-alpine
      command: ['sh', '-c', 'apk add --no-cache git openssh-client && cat']
      tty: true
'''

pipeline {
  agent {
    kubernetes {
      yaml podTemplateYaml
    }
  }

  options {
    timestamps()
    disableConcurrentBuilds()
  }

  environment {
    LITELLM_GITHUB_REPO = 'sridharac-ntap/litellm'
    GITOPS_GITHUB_REPO = 'sridharac-ntap/gitops'
    LITELLM_GIT_SSH = 'git@github.com:sridharac-ntap/litellm.git'
    GITOPS_GIT_SSH = 'git@github.com:sridharac-ntap/gitops.git'
    LITELLM_TEST_MODEL = 'gemini-3.5-flash-lite'
    LITELLM_TEST_BASE_URL = 'http://dev-litellm-gateway.litellm-dev.svc.cluster.local:4000'
  }

  stages {
    stage('Validate branch') {
      steps {
        script {
          if (!(env.BRANCH_NAME in ['dev', 'master'] || env.CHANGE_ID)) {
            currentBuild.result = 'NOT_BUILT'
            error("CI/CD is configured only for dev, master, and pull requests; got ${env.BRANCH_NAME}")
          }
        }
      }
    }

    stage('Live LiteLLM API tests') {
      steps {
        container('python') {
          script {
            if (env.CHANGE_ID) {
              withCredentials([
                usernamePassword(credentialsId: 'github-credentials', usernameVariable: 'GITHUB_USER', passwordVariable: 'GITHUB_TOKEN')
              ]) {
                sh '''
                  set -eu
                  python3 scripts/github_pr.py status \
                    "$LITELLM_GITHUB_REPO" "$GIT_COMMIT" pending \
                    "LiteLLM API tests are running." "jenkins/litellm-api-tests"
                '''
              }
            }
          }
          withCredentials([
            string(credentialsId: 'litellm-staging-api-key', variable: 'LITELLM_TEST_API_KEY')
          ]) {
            sh '''
              set -eu
              : "${LITELLM_TEST_BASE_URL:?Set LITELLM_TEST_BASE_URL in Jenkins}"
              : "${LITELLM_TEST_MODEL:?Set LITELLM_TEST_MODEL in Jenkins}"
              python3 -m unittest discover -s tests -p 'test_*.py' -v
            '''
          }
        }
      }
      post {
        always {
          script {
            if (env.CHANGE_ID && env.GIT_COMMIT) {
              def status = currentBuild.currentResult == 'SUCCESS' ? 'success' :
                (currentBuild.currentResult == 'ABORTED' ? 'error' : 'failure')
              withCredentials([
                usernamePassword(credentialsId: 'github-credentials', usernameVariable: 'GITHUB_USER', passwordVariable: 'GITHUB_TOKEN')
              ]) {
                container('python') {
                  withEnv(["TEST_STATUS=${status}"]) {
                    sh '''
                      set -eu
                      python3 scripts/github_pr.py status \
                        "$LITELLM_GITHUB_REPO" "$GIT_COMMIT" "$TEST_STATUS" \
                        "LiteLLM API tests ${TEST_STATUS}." "jenkins/litellm-api-tests"
                    '''
                  }
                }
              }
            }
          }
        }
      }
    }

    stage('Create dev to master PR') {
      when {
        branch 'dev'
      }
      steps {
        container('python') {
          withCredentials([
            usernamePassword(credentialsId: 'github-credentials', usernameVariable: 'GITHUB_USER', passwordVariable: 'GITHUB_TOKEN')
          ]) {
            sh '''
              set -eu
              python3 scripts/github_pr.py open \
                "$LITELLM_GITHUB_REPO" \
                dev master \
                "Promote tested dev to master" \
                "Automatically created after the LiteLLM Chat Completions API tests passed."
            '''
          }
        }
      }
    }

    stage('Select GHCR image tag') {
      when {
        branch 'master'
      }
      steps {
        script {
          def selectedTag = input(
            message: 'Enter the GHCR LiteLLM image tag (ghcr.io/berriai/litellm) validated for this release.',
            ok: 'Promote image',
            parameters: [
              string(
                name: 'LITELLM_IMAGE_TAG',
                defaultValue: 'v1.112.1',
                description: 'Example: v1.112.1'
              )
            ]
          )
          if (!(selectedTag ==~ /v[0-9]+\.[0-9]+\.[0-9]+([\-][0-9A-Za-z.-]+)?/)) {
            error('Image tag must be a valid version such as v1.112.1')
          }
          env.LITELLM_IMAGE_TAG = selectedTag
        }
      }
    }

    stage('Tag validated LiteLLM master') {
      when {
        branch 'master'
      }
      steps {
        sshagent(credentials: ['litellm-github-ssh', 'gitops-github-ssh']) {
          withCredentials([
            file(credentialsId: 'github-known-hosts', variable: 'GITHUB_KNOWN_HOSTS')
          ]) {
            container('python') {
              sh '''
                set -eu
                export GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=$GITHUB_KNOWN_HOSTS -o StrictHostKeyChecking=yes"
                git fetch --quiet --tags "$LITELLM_GIT_SSH"

                existing_tag="$(git tag --points-at "$GIT_COMMIT" | grep -E '^v1\\.0\\.[0-9]+$' | head -n 1 || true)"
                if [ -n "$existing_tag" ]; then
                  RELEASE_TAG="$existing_tag"
                else
                  all_tags="$(
                  {
                    git ls-remote --tags "$LITELLM_GIT_SSH"
                    git ls-remote --tags "$GITOPS_GIT_SSH"
                  } | awk '{ tag=$2; sub("refs/tags/", "", tag); sub(/\\^\\{\\}$/, "", tag); if (tag ~ /^v1\\.0\\.[0-9]+$/) print tag }' | sort -u
                  )"
                  RELEASE_TAG="$(printf '%s\\n' "$all_tags" | python3 -c '
import re
import sys

patches = []
for line in sys.stdin:
    match = re.fullmatch(r"v1\\.0\\.(\\d+)", line.strip())
    if match:
        patches.append(int(match.group(1)))
print(f"v1.0.{max(patches) + 1}" if patches else "v1.0.0")
')"
                fi
                echo "Creating matching LiteLLM and GitOps release tag: $RELEASE_TAG"

                git config user.name "Jenkins Release Bot"
                git config user.email "jenkins@users.noreply.github.com"
                if ! git show-ref --verify --quiet "refs/tags/$RELEASE_TAG"; then
                  git tag -a "$RELEASE_TAG" -m "Validated LiteLLM release $RELEASE_TAG" "$GIT_COMMIT"
                fi
                git push "$LITELLM_GIT_SSH" "refs/tags/$RELEASE_TAG"
                printf '%s' "$RELEASE_TAG" > "$WORKSPACE/release-tag"
              '''
            }
          }
        }
      }
    }

    stage('Promote staging and open production PR') {
      when {
        branch 'master'
      }
      steps {
        script {
          env.RELEASE_TAG = readFile("${env.WORKSPACE}/release-tag").trim()
        }
        sshagent(credentials: ['gitops-github-ssh']) {
          withCredentials([
            file(credentialsId: 'github-known-hosts', variable: 'GITHUB_KNOWN_HOSTS')
          ]) {
            container('python') {
              withEnv(["PROMOTION_TAG=${env.RELEASE_TAG}", "IMAGE_TAG=${env.LITELLM_IMAGE_TAG}"]) {
                sh '''
                  set -eu
                  export GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=$GITHUB_KNOWN_HOSTS -o StrictHostKeyChecking=yes"
                  workdir="$WORKSPACE/gitops-staging-$BUILD_NUMBER"
                  mkdir -p "$workdir"
                  cd "$workdir"
                  git clone --single-branch --branch master "$GITOPS_GIT_SSH" repo
                  cd repo
                  branch="promote/staging/$PROMOTION_TAG"
                  git checkout -b "$branch"
                  git config user.name "Jenkins Promotion Bot"
                  git config user.email "jenkins@users.noreply.github.com"
                  python3 "$WORKSPACE/scripts/promote_gitops_values.py" \
                    image deploy/helm/litellm/values/values-gcp-staging.yaml "$IMAGE_TAG"

                  if git diff --quiet; then
                    echo "Staging already uses image $IMAGE_TAG; no staging PR is needed."
                  else
                    git add deploy/helm/litellm/values/values-gcp-staging.yaml
                    git commit -m "ci: promote LiteLLM $IMAGE_TAG to staging"
                    existing_ref="$(git ls-remote --heads origin "refs/heads/$branch" | awk 'NR == 1 { print $1 }')"
                    if [ -n "$existing_ref" ]; then
                      git push --force-with-lease="refs/heads/$branch:$existing_ref" origin "$branch"
                    else
                      git push origin "$branch"
                    fi
                    printf '%s' "$branch" > "$WORKSPACE/staging-branch"
                  fi
                '''
              }

              script {
                def stagingBranch = fileExists("${env.WORKSPACE}/staging-branch")
                  ? readFile("${env.WORKSPACE}/staging-branch").trim()
                  : ''
                if (stagingBranch) {
                  withEnv([
                    "STAGING_BRANCH=${stagingBranch}",
                    "PROMOTION_TAG=${env.RELEASE_TAG}",
                    "IMAGE_TAG=${env.LITELLM_IMAGE_TAG}"
                  ]) {
                    withCredentials([
                      usernamePassword(credentialsId: 'github-credentials', usernameVariable: 'GITHUB_USER', passwordVariable: 'GITHUB_TOKEN')
                    ]) {
                      sh '''
                        set -eu
                        pr_number="$(python3 scripts/github_pr.py open \
                          "$GITOPS_GITHUB_REPO" \
                          "$STAGING_BRANCH" master \
                          "Promote LiteLLM $IMAGE_TAG to staging" \
                          "Automated staging promotion for $PROMOTION_TAG. Live API tests passed before this PR was created.")"
                        echo "Approving and merging staging PR #$pr_number"
                        python3 scripts/github_pr.py approve-merge "$GITOPS_GITHUB_REPO" "$pr_number"
                      '''
                    }
                  }
                }
              }

              withEnv(["PROMOTION_TAG=${env.RELEASE_TAG}", "IMAGE_TAG=${env.LITELLM_IMAGE_TAG}"]) {
                sh '''
                  set -eu
                  export GIT_SSH_COMMAND="ssh -o UserKnownHostsFile=$GITHUB_KNOWN_HOSTS -o StrictHostKeyChecking=yes"
                  workdir="$WORKSPACE/gitops-prod-$BUILD_NUMBER"
                  mkdir -p "$workdir"
                  cd "$workdir"
                  git clone --single-branch --branch master "$GITOPS_GIT_SSH" repo
                  cd repo
                  branch="promote/prod/$PROMOTION_TAG"
                  git checkout -b "$branch"
                  git config user.name "Jenkins Promotion Bot"
                  git config user.email "jenkins@users.noreply.github.com"
                  python3 "$WORKSPACE/scripts/promote_gitops_values.py" \
                    image deploy/helm/litellm/values/values-gcp-prod.yaml "$IMAGE_TAG"
                  python3 "$WORKSPACE/scripts/promote_gitops_values.py" \
                    production-revision deploy/helm/litellm/applications/prod.yaml "$PROMOTION_TAG"
                  git add deploy/helm/litellm/values/values-gcp-prod.yaml \
                    deploy/helm/litellm/applications/prod.yaml
                  git commit -m "ci/cd: promote LiteLLM $IMAGE_TAG to production"
                  git tag -a "$PROMOTION_TAG" -m "LiteLLM production promotion $PROMOTION_TAG"
                  existing_ref="$(git ls-remote --heads origin "refs/heads/$branch" | awk 'NR == 1 { print $1 }')"
                  if [ -n "$existing_ref" ]; then
                    git push --force-with-lease="refs/heads/$branch:$existing_ref" origin "$branch"
                  else
                    git push origin "$branch"
                  fi
                  git push origin "refs/tags/$PROMOTION_TAG"
                  printf '%s' "$branch" > "$WORKSPACE/prod-branch"
                '''
              }

              withEnv([
                "PROMOTION_TAG=${env.RELEASE_TAG}",
                "IMAGE_TAG=${env.LITELLM_IMAGE_TAG}"
              ]) {
                withCredentials([
                  usernamePassword(credentialsId: 'github-credentials', usernameVariable: 'GITHUB_USER', passwordVariable: 'GITHUB_TOKEN')
                ]) {
                  sh '''
                    set -eu
                    branch="$(cat "$WORKSPACE/prod-branch")"
                    python3 scripts/github_pr.py open \
                      "$GITOPS_GITHUB_REPO" "$branch" master \
                      "PROD approval required: LiteLLM $IMAGE_TAG" \
                      "Production promotion for $PROMOTION_TAG after staging soaking period. The production image tag and Argo CD source revision are updated in this PR. Human review and merge are required."
                  '''
                }
              }
            }
          }
        }
      }
    }
  }
}
