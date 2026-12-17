# Discord-аналитика

Проект для сбора и анализа активности на серверах Discord.

## Локальная инфраструктура

Нужны Docker Compose с поддержкой `include` и [just](https://github.com/casey/just). Команда `just` показывает список команд. Общая конфигурация находится в [compose.yaml](docker_compose/compose.yaml).

| Сервис | Запуск | Остановка | С хоста | В сети Compose |
| --- | --- | --- | --- | --- |
| Kafka | `just kafka` | `just kafka-down` | `127.0.0.1:9092` | `kafka:29092` |
| Schema Registry | `just registry` | `just registry-down` | [Список схем](http://127.0.0.1:8081/subjects) | `http://schema_registry:8081` |
| CockroachDB | `just cockroach` | `just cockroach-down` | `127.0.0.1:26257` | `cockroach:26257` |
| Elasticsearch | `just elastic` | `just elastic-down` | `http://127.0.0.1:9200` | `http://elasticsearch:9200` |
| S3 (Moto) | `just s3` | `just s3-down` | `http://127.0.0.1:5000` | `http://s3:5000` |

`just registry` запускает и Kafka. Для управления всеми сервисами используйте `just up`, `just ps` и `just down`. Для просмотра логов выполните `just logs` или, например, `just logs kafka`.

Команда `just sql` открывает SQL-консоль CockroachDB. [Веб-интерфейс](http://127.0.0.1:8080) доступен на порту 8080. Локальные CockroachDB и Moto хранят данные в памяти до остановки. Kafka и схемы сохраняются в томе Docker.

## Elasticsearch

Подключение задают `ELASTICSEARCH_URL` (по умолчанию `http://127.0.0.1:9200`) и необязательный `ELASTICSEARCH_API_KEY`. Для ленты используется `ELASTICSEARCH_MESSAGE_INDEX` (`analytics-messages-v1`), для остальных проекций — `ELASTICSEARCH_ANALYTICS_PREFIX` (`analytics`). Локальный контейнер работает без авторизации.

Ридеры доступны в `Scope.REQUEST` Dishka. Перед запуском чтения получите `AnalyticsProjectionWriter` в процессе записи, чтобы создать недостающие индексы. Данные попадают в поиск после refresh. Для [статистики](src/application/ports/readers/statistics/reader.py) нужны поддержка Point in Time и скрипты Painless. В запросах с голосовыми метриками укажите подтверждённое время `data_as_of`.

## Protobuf

Kafka использует только [Protobuf-схемы событий](src/infra/adapters/message_broker/protobuf/v1/). Старые сообщения в формате JSON не поддерживаются. В Inbox и Outbox данные по-прежнему хранятся в JSON.

После изменения `.proto` пересоберите `events.pb` и добавьте его в тот же коммит.

```sh
root=src/infra/adapters/message_broker/protobuf
uv run --locked protoc -I "$root" --descriptor_set_out="$root/events.pb" "$root"/v*/*.proto
```

## Хранение медиа

Для работы с медиа укажите имя существующего бакета в `S3_BUCKET` и регион в `AWS_DEFAULT_REGION`. Для S3-совместимого сервиса можно задать `S3_ENDPOINT_URL`. Клиент использует стандартные источники учётных данных AWS, включая профиль, роль или переменные `AWS_ACCESS_KEY_ID` и `AWS_SECRET_ACCESS_KEY`.

## CockroachDB

Для подключения через SQLAlchemy используйте диалект `cockroachdb+asyncpg`. Для существующих таблиц Inbox и Outbox перед обновлением примените [миграцию версии контракта](migrations/001_event_version.sql), затем [индексы активных очередей](migrations/002_active_queues.sql).

## Тесты

Нужны Python 3.15 и uv. Для интеграционных тестов Testcontainers запускает временные CockroachDB, Kafka, Schema Registry, Elasticsearch и Moto. Тесты CockroachDB работают в отдельных схемах.

| Команда | Что запускает |
| --- | --- |
| `just unit` | Модульные тесты без Docker |
| `just contract` | Контрактные тесты Protobuf без Docker |
| `just integration` | Интеграционные тесты через Testcontainers |
| `just test` | Весь набор с покрытием кода |
| `just test-docker` | Весь набор в Docker Compose, без локального Python и uv |

Без just можно выполнить `uv run --locked pytest --cov=src` или `docker compose -f docker_compose/tests.yaml run --build --rm tests`.
