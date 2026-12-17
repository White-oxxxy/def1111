set dotenv-load

compose := if path_exists(".dev.env") == "true" { "docker compose --env-file .dev.env" } else { "docker compose" }
infra := compose + " -f docker_compose/compose.yaml"

default:
    @just --list

up:
    {{ infra }} up -d --wait

down: vector-down
    {{ infra }} --profile logging down

ps:
    {{ infra }} --profile logging ps -a

logs $service="":
    {{ infra }} logs --tail=100 -f ${service:+"$service"}

kafka:
    {{ infra }} up -d --wait kafka

kafka-down:
    {{ infra }} stop kafka

registry:
    {{ infra }} up -d --wait schema_registry

registry-down:
    {{ infra }} stop schema_registry

vector: kafka
    @{{ infra }} run --rm --no-deps -T vector --config /etc/vector/stdin.yaml --config /etc/vector/config.yaml

vector-up:
    {{ infra }} up -d --wait vector

vector-down:
    @{{ infra }} --profile logging ps -aq vector | while read -r container; do docker stop "$container"; done

run-logs:
    bash -o pipefail -c 'LOG_FORMAT=json uv run --locked discord-analytics | just vector'

cockroach:
    {{ infra }} up -d --wait cockroach

cockroach-down:
    {{ infra }} stop cockroach

sql: cockroach
    {{ infra }} exec cockroach cockroach sql --insecure

s3:
    {{ infra }} up -d --wait s3

s3-down:
    {{ infra }} stop s3

elastic:
    {{ infra }} up -d --wait elasticsearch

elastic-down:
    {{ infra }} stop elasticsearch

test-docker:
    {{ compose }} -f docker_compose/tests.yaml run --build --rm tests

test:
    uv run --locked pytest --cov=src

unit:
    uv run --locked pytest tests/unit

contract:
    uv run --locked pytest tests/contract

integration:
    uv run --locked pytest tests/integration

_check-app:
    @test -s docker_compose/app.yaml || { echo "Для FastAPI пока не настроен docker_compose/app.yaml" >&2; exit 1; }

app: _check-app
    {{ compose }} -f docker_compose/app.yaml up -d --build

app-down: _check-app
    {{ compose }} -f docker_compose/app.yaml down

run:
    uv run uvicorn bootstrap.app:create_app --factory --app-dir src --reload
