# Story 028 — Docker Compose and App Runtime Verification

## Completed work

- Added `DockerComposeConfigurationTest` and the dedicated `composeConfigTest` Gradle task to validate the repository-root `docker-compose.yml` with the Docker Compose CLI.
- Kept this check out of the ordinary `test` task so the backend unit suite does not require Docker Compose.
- Documented the Compose test task in the backend README.
- Started the Compose stack from a stopped baseline. PostgreSQL and Kafka became healthy, the backend started, and the frontend served its development page.
- Verified backend health, the seeded demo-auth endpoint, and the frontend over HTTP; each returned HTTP 200.
- Stopped the services started for this check without removing persistent volumes.

## Pending work

- Verify database and upload-volume persistence across a Compose restart.
- The host-local Kafka integration suite was intentionally not run; provider-backed ingestion was also outside this verification.

## Validation performed

- `./gradlew composeConfigTest test --console=plain`: 1 Compose test and 109 backend tests passed.
- `JAVA_TOOL_OPTIONS=-Dapi.version=1.44 ./gradlew integrationTest correctnessTest --console=plain`: 2 Docker-backed integration tests and 38 correctness tests passed. These use Testcontainers and do not depend on host-local Kafka.
- Frontend `npm test`, `npm run build`, and `npm run lint` passed; 8 frontend tests passed.
- Docker Compose configuration validation passed; Compose runtime reached healthy PostgreSQL/Kafka states and returned HTTP 200 for backend health, demo authentication, and frontend.
- The first backend health request arrived during Spring startup and was reset; the health endpoint returned HTTP 200 after startup completed.
- `localIntegrationTest` was not run because it uses the host-local Kafka broker.

## Next implementation item

Verify database and upload-volume persistence across a Compose restart without deleting named volumes.
