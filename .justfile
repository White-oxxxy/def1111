set dotenv-load

compose := if path_exists(".dev.env") == "true" { "docker compose --env-file .dev.env" } else { "docker compose" }
infra := compose + " -f docker_compose/compose.yaml"

default:
    @just --list

up:
    {{ infra }} up -d --wait

down:
    {{ infra }} down

ps:
    {{ infra }} ps -a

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

app:
    {{ compose }} -f docker_compose/app.yaml up -d --build

app-down:
    {{ compose }} -f docker_compose/app.yaml down

run:
    uv run uvicorn bootstrap.app:create_app --factory --app-dir src --reload
