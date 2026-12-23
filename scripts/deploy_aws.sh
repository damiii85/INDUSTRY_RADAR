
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

PREVIOUS_CONFIG_FILES=$(docker inspect \
    -f '{{index .Config.Labels "com.docker.compose.project.config_files"}}' \
    "$WEB_CONTAINER")

IFS=',' read -r -a PREVIOUS_FILES <<< "$PREVIOUS_CONFIG_FILES"

PREVIOUS_COMPOSE_ARGS=()

for file in "${PREVIOUS_FILES[@]}"; do
    test -r "$file"
    PREVIOUS_COMPOSE_ARGS+=(-f "$file")
done

test "${#PREVIOUS_COMPOSE_ARGS[@]}" -gt 0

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
echo "Checking new image before deployment"

compose run --rm --no-deps \
    --entrypoint python web \
    backend/manage.py check --deploy

echo "[5/8] Backing up PostgreSQL"

BACKUP_DIR="$RELEASES_DIR/.backups"
mkdir -p "$BACKUP_DIR"

BACKUP_FILE="$BACKUP_DIR/${COMMIT_SHA}-${CI_JOB_ID:-$$}.dump"

docker exec "$DB_CONTAINER" sh -c \
    'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
    > "${BACKUP_FILE}.tmp"

test -s "${BACKUP_FILE}.tmp"
docker exec -i "$DB_CONTAINER" pg_restore -l \
    < "${BACKUP_FILE}.tmp" > /dev/null
mv "${BACKUP_FILE}.tmp" "$BACKUP_FILE"

rollback() {
    echo "Deployment failed. Attempting rollback."
    echo "Failed container logs:"
    docker logs --tail 100 "$WEB_CONTAINER" 2>&1 || true

    echo "Failed container health check:"
    docker inspect -f '{{json .State.Health}}' "$WEB_CONTAINER" || true

    local rollback_file="$RELEASE_DIR/compose.rollback.yml"

    cat > "$rollback_file" <<EOF
services:
  web:
    image: $ROLLBACK_IMAGE
EOF

    if docker compose \
        --project-name "$PROJECT" \
        --env-file "$ENV_FILE" \
        "${PREVIOUS_COMPOSE_ARGS[@]}" \
        -f "$rollback_file" \
        up -d --no-deps --no-build --pull never \
        --force-recreate --wait --wait-timeout 240 web; then

        echo "Previous image and Compose configuration restored."
        echo "Database migrations require separate review."
        return 0
    else
        echo "Rollback failed. Manual recovery required."
        return 1
    fi
}
echo "[6/8] Deploying backend"

if ! compose up -d --no-deps --no-build --pull never \
    --force-recreate --wait --wait-timeout 240 web; then

    rollback || echo "Rollback failed. Manual recovery required."
    exit 1
fi

echo "[7/8] Checking container health and image"

EXPECTED_IMAGE_ID=$(docker image inspect -f '{{.Id}}' "$NEW_IMAGE")
ACTUAL_IMAGE_ID=$(docker inspect -f '{{.Image}}' "$WEB_CONTAINER")
HEALTH_STATUS=$(docker inspect -f '{{.State.Health.Status}}' "$WEB_CONTAINER")

if [[ "$HEALTH_STATUS" != "healthy" || "$ACTUAL_IMAGE_ID" != "$EXPECTED_IMAGE_ID" ]]; then
    echo "Container health or image verification failed."
    rollback || echo "Rollback failed. Manual recovery required."
    exit 1
fi

echo "[8/8] Deployment completed"

echo "$COMMIT_SHA" > "$RELEASES_DIR/.last-successful-release"

compose ps

echo "Successfully deployed: $COMMIT_SHA"
