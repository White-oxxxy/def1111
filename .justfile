set dotenv-load

compose := if path_exists(".dev.env") == "true" { "docker compose --env-file .dev.env" } else { "docker compose" }
services := compose + " -f docker_compose/compose.yaml"

infrastructure := env("DISCORD_INFRASTRUCTURE", "../discord-infrastructure")
contracts := env("DISCORD_CONTRACTS", "../discord-contracts")
protobuf := "src/infra/adapters/message_broker/protobuf"

default:
    @just --list

up:
    {{ services }} up -d --wait

down:
    {{ services }} down

ps:
    {{ services }} ps -a

logs $service="":
    {{ services }} logs --tail=100 -f ${service:+"$service"}

run-logs:
    bash -o pipefail -c 'LOG_FORMAT=json uv run --locked discord-analytics | just --justfile "$1/.justfile" vector' _ "{{ infrastructure }}"

cockroach:
    {{ services }} up -d --wait cockroach

cockroach-down:
    {{ services }} stop cockroach

sql: cockroach
    {{ services }} exec cockroach cockroach sql --insecure

s3:
    {{ services }} up -d --wait s3

s3-down:
    {{ services }} stop s3

elastic:
    {{ services }} up -d --wait elasticsearch

elastic-down:
    {{ services }} stop elasticsearch

test-docker:
    just --justfile "{{ infrastructure }}/.justfile" registry
    {{ compose }} -f docker_compose/tests.yaml run --build --rm tests

test:
    uv run --locked pytest --cov=src

unit:
    uv run --locked pytest tests/unit

contract:
    uv run --locked pytest tests/contract

check-contracts:
    just --justfile "{{ contracts }}/.justfile" build
    diff -u "{{ protobuf }}/events.lock" "{{ contracts }}/dist/events.lock"
    cmp "{{ protobuf }}/events.pb" "{{ contracts }}/dist/events.pb"
    just contract

[script('bash', '-eu')]
update-contracts:
    just --justfile "{{ contracts }}/.justfile" check "{{ justfile_directory() }}/{{ protobuf }}"
    target="{{ protobuf }}"
    backup=$(mktemp -d)
    cp "$target/events.pb" "$target/events.lock" "$backup/"
    trap 'mv "$backup/events.pb" "$backup/events.lock" "$target/"; rmdir "$backup"' EXIT
    cp "{{ contracts }}/dist/events.pb" "{{ contracts }}/dist/events.lock" "$target/"
    just contract
    trap - EXIT
    rm "$backup/events.pb" "$backup/events.lock"
    rmdir "$backup"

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
