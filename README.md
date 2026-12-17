# Discord-аналитика

Проект для сбора и анализа активности на серверах Discord.

## Локальная инфраструктура

Нужны Docker Compose с поддержкой `include` и [just](https://github.com/casey/just). Команда `just` показывает список команд. Общая конфигурация находится в [compose.yaml](docker_compose/compose.yaml).

| Сервис | Запуск | Остановка | С хоста | В сети Compose |
| --- | --- | --- | --- | --- |
| Kafka | `just kafka` | `just kafka-down` | `127.0.0.1:9092` | `kafka:29092` |
| Schema Registry | `just registry` | `just registry-down` | [Список схем](http://127.0.0.1:8081/subjects) | `http://schema_registry:8081` |
| Vector | `just vector-up` | `just vector-down` | `127.0.0.1:24224` | `vector:24224` |
| CockroachDB | `just cockroach` | `just cockroach-down` | `127.0.0.1:26257` | `cockroach:26257` |
| Elasticsearch | `just elastic` | `just elastic-down` | `http://127.0.0.1:9200` | `http://elasticsearch:9200` |
| S3 (Moto) | `just s3` | `just s3-down` | `http://127.0.0.1:5000` | `http://s3:5000` |

`just registry` запускает и Kafka. Для управления фоновыми сервисами используйте `just up`, `just ps` и `just down`. Для просмотра логов выполните `just logs` или, например, `just logs kafka`.

Команда `just sql` открывает SQL-консоль CockroachDB. [Веб-интерфейс](http://127.0.0.1:8080) доступен на порту 8080. Локальные CockroachDB и Moto хранят данные в памяти до остановки. Kafka хранит топики и схемы в томе Docker.

## FastAPI

`just run` запускает Uvicorn с фабрикой `bootstrap.app:create_app`. Фабрика и зависимости FastAPI и Uvicorn пока не добавлены. Команды `just app` и `just app-down` зарезервированы для отдельного [app.yaml](docker_compose/app.yaml).

## Отправка логов в Kafka

Точка входа Analytics пока выводит одну запись о запуске и завершается. [Настройка structlog](src/infra/adapters/log/main.py) поддерживает Python logging и structlog с `log_type` равным `dev` или `analytic`.

| Команда | Результат |
| --- | --- |
| `LOG_FORMAT=console uv run --locked discord-analytics` | Читаемый вывод в терминале |
| `uv run --locked discord-analytics` | JSON в stdout по умолчанию |
| `just run-logs` | Отправка тестовой записи через [Vector](docker_compose/vector/config.yaml) в Kafka |
| `just vector` | Чтение JSON из stdin до закрытия потока |

Формат выбирается через `LOG_FORMAT=json` или `LOG_FORMAT=console`. Для отладки укажите `LOG_LEVEL=DEBUG` вместо `INFO`. Команды отправки используют JSON. Топик задаётся через `KAFKA_LOG_TOPIC` (по умолчанию `analytics.logs.v1`), порт приёма Docker — через `VECTOR_PORT` (по умолчанию `24224`).

`just vector-up` запускает Vector и Kafka для приёма логов по протоколу Fluent. Профиль `logging` исключён из обычного `just up`.

## Elasticsearch

Подключение задают `ELASTICSEARCH_URL` (по умолчанию `http://127.0.0.1:9200`) и необязательный `ELASTICSEARCH_API_KEY`. Для ленты используется `ELASTICSEARCH_MESSAGE_INDEX` (`analytics-messages-v1`), для остальных проекций — `ELASTICSEARCH_ANALYTICS_PREFIX` (`analytics`). Локальный контейнер работает без авторизации.

Ридеры доступны в `Scope.REQUEST` Dishka. При создании [AnalyticsProjectionHandler](src/infra/projections/handler.py) в `Scope.REQUEST` с сессией Inbox провайдеры записи создают недостающие индексы. Данные попадают в поиск после refresh. Для [статистики](src/application/ports/readers/statistics/reader.py) нужны поддержка Point in Time и скрипты Painless. В запросах с голосовыми метриками укажите подтверждённое время `data_as_of`.

## Protobuf

Для интеграционных событий Kafka используются только [Protobuf-схемы событий](src/infra/adapters/message_broker/protobuf/v1/). Старые сообщения в формате JSON не поддерживаются. В Inbox и Outbox данные по-прежнему хранятся в JSON.

После изменения `.proto` пересоберите `events.pb` и добавьте его в тот же коммит.

```sh
root=src/infra/adapters/message_broker/protobuf
uv run --locked protoc -I "$root" --descriptor_set_out="$root/events.pb" "$root"/v*/*.proto
```

## Хранение медиа

Для работы с медиа укажите имя существующего бакета в `S3_BUCKET` и регион в `AWS_DEFAULT_REGION`. Для S3-совместимого сервиса можно задать `S3_ENDPOINT_URL`. Клиент использует стандартные источники учётных данных AWS, включая профиль, роль или переменные `AWS_ACCESS_KEY_ID` и `AWS_SECRET_ACCESS_KEY`.

Для [процессора загрузки](src/infra/adapters/media_files/processor.py) задайте `COLLECTOR_MEDIA_URL` с базовым путём к файлам Collector. Адаптер выполняет `GET {COLLECTOR_MEDIA_URL}/{capture_id}` и ожидает байты файла с исходным `Content-Type`. При наличии `COLLECTOR_MEDIA_TOKEN` он передаёт Bearer-токен. Хранилище должно поддерживать условное создание объекта с `If-None-Match: *`.

По умолчанию процессор захватывает задачу на 120 секунд (`MEDIA_UPLOAD_LEASE_SECONDS`) и делает до 6 попыток (`MEDIA_UPLOAD_MAX_ATTEMPTS`). Начальная и максимальная задержки задаются в секундах через `MEDIA_UPLOAD_RETRY_SECONDS` и `MEDIA_UPLOAD_MAX_RETRY_SECONDS`. Обработчик `MediaStaged` регистрирует задачу в `media_files`. Запуск фоновых процессов пока не подключён.

## CockroachDB

Для подключения через SQLAlchemy используйте диалект `cockroachdb+asyncpg`. Для существующих таблиц Inbox и Outbox перед обновлением примените [миграцию версии контракта](migrations/001_event_version.sql), затем [индексы активных очередей](migrations/002_active_queues.sql).

Для существующей таблицы `media_files` в Analytics примените [миграцию 003](migrations/003_media_uploads.sql). Старые записи попадут в очередь после получения соответствующего `MediaStaged` с идентификатором копии Collector.

Перед [миграцией 004](migrations/004_inbox_subscriptions.sql) приостановите запись в Inbox и обработку очереди. Выполняйте операторы по очереди отдельными транзакциями. Миграция сохраняет статусы, относит события активности Analytics к `projection`, остальные записи к `command` и заменяет уникальность `event_id` на `(subscription, event_id)`. После миграции запускайте только новую версию процессов.

## Тесты

Нужны Python 3.15.1 и uv. Для интеграционных тестов Testcontainers запускает временные CockroachDB, Kafka, Schema Registry, Elasticsearch и Moto. Тесты CockroachDB работают в отдельных схемах.

| Команда | Что запускает |
| --- | --- |
| `just unit` | Модульные тесты без Docker |
| `just contract` | Контрактные тесты Protobuf без Docker |
| `just integration` | Интеграционные тесты через Testcontainers |
| `just test` | Весь набор с покрытием кода |
| `just test-docker` | Весь набор в Docker Compose, без локального Python и uv |

Без just можно выполнить `uv run --locked pytest --cov=src` или `docker compose -f docker_compose/tests.yaml run --build --rm tests`.
