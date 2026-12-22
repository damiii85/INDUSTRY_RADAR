
#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

BASE_DIR="/home/ubuntu/industry-radar"
SHARED_DIR="$BASE_DIR/shared"
RELEASES_DIR="$BASE_DIR/releases"

PROJECT="industry-radar-deploy"
WEB_CONTAINER="${PROJECT}-web-1"
DB_CONTAINER="${PROJECT}-db-1"
DB_VOLUME="${PROJECT}_deploy_postgres_data"

ENV_FILE="$SHARED_DIR/production.env"
RUNTIME_FILE="$SHARED_DIR/compose.runtime.yml"

COMMIT_SHA="${CI_COMMIT_SHA:-$(git rev-parse HEAD)}"
RELEASE_DIR="$RELEASES_DIR/$COMMIT_SHA"
NEW_IMAGE="industry-radar:$COMMIT_SHA"
OVERRIDE_FILE="$RELEASE_DIR/compose.ci.yml"

export DEPLOY_ENV_FILE="$ENV_FILE"

# Prevent concurrent deployments.
exec 9>"$RELEASES_DIR/.deploy.lock"
flock -n 9 || {
    echo "Another deployment is running."
    exit 1
}

echo "[1/8] Checking deployment environment"

test -r "$ENV_FILE"
test -r "$RUNTIME_FILE"

docker volume inspect "$DB_VOLUME" >/dev/null

test "$(docker inspect -f '{{.State.Health.Status}}' "$DB_CONTAINER")" = "healthy"
test "$(docker inspect -f '{{.State.Health.Status}}' "$WEB_CONTAINER")" = "healthy"

PREVIOUS_IMAGE=$(docker inspect -f '{{.Image}}' "$WEB_CONTAINER")
ROLLBACK_IMAGE="industry-radar:rollback-${CI_JOB_ID:-$$}"

docker image tag "$PREVIOUS_IMAGE" "$ROLLBACK_IMAGE"

echo "[2/8] Preparing release directory"

mkdir -p "$RELEASE_DIR"

git archive "$COMMIT_SHA" | tar -x -C "$RELEASE_DIR"

cat > "$OVERRIDE_FILE" <<EOF
services:
  web:
    image: $NEW_IMAGE
EOF

compose() {
    docker compose \
        --project-name "$PROJECT" \
        --env-file "$ENV_FILE" \
        -f "$RELEASE_DIR/compose.deploy.yml" \
        -f "$RELEASE_DIR/compose.aws.yml" \
        -f "$RUNTIME_FILE" \
        -f "$OVERRIDE_FILE" \
        "$@"
}

echo "[3/8] Validating Docker Compose configuration"

compose config --quiet

echo "[4/8] Building new Docker image"

compose build web

echo "[5/8] Backing up PostgreSQL"

BACKUP_DIR="$RELEASES_DIR/.backups"
mkdir -p "$BACKUP_DIR"

BACKUP_FILE="$BACKUP_DIR/${COMMIT_SHA}-${CI_JOB_ID:-$$}.dump"

docker exec "$DB_CONTAINER" sh -c \
    'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
    > "${BACKUP_FILE}.tmp"

test -s "${BACKUP_FILE}.tmp"
mv "${BACKUP_FILE}.tmp" "$BACKUP_FILE"

rollback() {
    echo "Deployment failed. Attempting image rollback."

    cat > "$OVERRIDE_FILE" <<EOF
services:
  web:
    image: $ROLLBACK_IMAGE
EOF

    compose up -d --no-deps --no-build \
        --force-recreate --wait --wait-timeout 240 web

    echo "Previous image restored."
    echo "Database migrations require separate review."
}

echo "[6/8] Deploying backend"

if ! compose up -d --no-deps --no-build \
    --force-recreate --wait --wait-timeout 240 web; then

    rollback || echo "Rollback failed. Manual recovery required."
    exit 1
fi

echo "[7/8] Checking container health"

if [ "$(docker inspect -f '{{.State.Health.Status}}' "$WEB_CONTAINER")" != "healthy" ]; then
    rollback || echo "Rollback failed. Manual recovery required."
    exit 1
fi

echo "[8/8] Deployment completed"

echo "$COMMIT_SHA" > "$RELEASES_DIR/.last-successful-release"

compose ps

echo "Successfully deployed: $COMMIT_SHA"
