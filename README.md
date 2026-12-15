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
