# Discord-аналитика

Проект для сбора и анализа активности на серверах Discord.

## Kafka и Schema Registry

Для запуска локальной инфраструктуры нужен Docker Compose.

```sh
docker compose -f docker_compose/kafka.yaml up -d --wait
```

| Сервис | С хоста | В сети Compose |
| --- | --- | --- |
| Kafka | `127.0.0.1:9092` | `kafka:29092` |
| Schema Registry | [Список схем](http://127.0.0.1:8081/subjects) | `http://schema_registry:8081` |

## Protobuf

Kafka использует только [Protobuf-схемы событий](src/infra/adapters/message_broker/protobuf/v1/). Старые сообщения в формате JSON не поддерживаются. В Inbox и Outbox данные по-прежнему хранятся в JSON.

После изменения `.proto` пересоберите `events.pb` и добавьте его в тот же коммит.

```sh
root=src/infra/adapters/message_broker/protobuf
uv run --locked protoc -I "$root" --descriptor_set_out="$root/events.pb" "$root"/v*/*.proto
```

## Хранение медиа

Для работы с медиа укажите имя существующего бакета в `S3_BUCKET` и регион в `AWS_DEFAULT_REGION`. Для S3-совместимого сервиса можно задать `S3_ENDPOINT_URL`. Клиент использует стандартные источники учётных данных AWS, включая профиль, роль или переменные `AWS_ACCESS_KEY_ID` и `AWS_SECRET_ACCESS_KEY`.

## Тесты

Для запуска всех тестов в Docker выполните команду из корня проекта. Compose сам запустит Kafka и Schema Registry.

```sh
docker compose -f docker_compose/kafka.yaml run --build --rm registry-tests
```

Для модульных тестов без Docker нужны Python 3.15 и uv.

```sh
uv run --locked python -m unittest discover -s tests
```

Для существующих таблиц Inbox и Outbox перед обновлением примените [миграцию версии контракта](migrations/001_event_version.sql).

## Остановка

```sh
docker compose -f docker_compose/kafka.yaml down
```

Данные Kafka и схемы сохраняются в томе Docker.
