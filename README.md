# Discord-аналитика

Проект для сбора и анализа активности на серверах Discord.

## Доменная модель

[BaseValueObject](src/domain/values/base.py) объединяет простые значения `SimpleValueObject[T]` и составные `CompositeValueObject`. Оба вида проверяют свои инварианты при создании. Общие проверки находятся в [валидаторах](src/domain/validators/). [Фабрики](src/domain/factories/) создают события сообщений и голоса. [Политики](src/domain/policies/) определяют свежесть текста и медиа и правила приёма наблюдений Stage. [Агрегаты](src/domain/aggregates/) применяют события и восстанавливают состояние из истории.

Модульные проверки домена запускаются командой `uv run --locked pytest tests/unit/domain` из корня сервиса.

## Конфигурация

Для запуска с хоста используйте [config/config.toml](config/config.toml), для Compose — [config/docker.toml](config/docker.toml). Чтобы переопределить настройки, скопируйте подходящий файл в `config/config.local.toml`. Загрузчик выбирает явный путь, затем `CONFIG_PATH`, затем `./config/config.toml`.

[Загрузчик](src/infra/config_loader.py) преобразует секции TOML в датаклассы через Adaptix, добавляет секреты из окружения и вызывает валидатор каждой загруженной секции. Например, [KafkaConfigValidator](src/infra/adapters/message_broker/config_validator.py) проверяет адреса, пару SASL и совместимость настроек доставки. Прямое создание датакласса только сохраняет переданные значения.

При вызове `create_container(process="outbox")` [конфигурация процесса](src/bootstrap/config.py) проверяется до создания контейнера. [Провайдер Dishka](src/bootstrap/ioc/providers/config.py) передаёт экземпляры настроек адаптерам. Для независимой проверки TOML можно вызвать `load_process_config("outbox", path)`. Вызов `create_container()` без процесса сохраняет ленивую загрузку полного конфига для тестов компонентов.

### Фабрики и провайдеры

Приложение получает клиент или адаптер через Dishka. Фабрика собирает клиент из проверенных настроек при первом запросе. Провайдер управляет ресурсом в `Scope.APP` и закрывает его при завершении работы контейнера. Сессии БД открываются в `Scope.REQUEST`.

| Фабрики | Провайдер |
| --- | --- |
| [KafkaBrokerFactory, SchemaRegistryClientFactory](src/infra/adapters/message_broker/factory.py) | [MessageBrokerProvider](src/bootstrap/ioc/providers/infra/message_broker.py) |
| [CockroachEngineFactory, CockroachSessionFactory](src/infra/db/factory.py) | [DatabaseProvider](src/bootstrap/ioc/providers/infra/database.py) |
| [ElasticsearchClientFactory](src/infra/adapters/elasticsearch/factory.py) | [ElasticsearchProvider](src/bootstrap/ioc/providers/infra/elasticsearch.py) |
| [S3ClientFactory](src/infra/adapters/s3/factory.py) | [S3Provider](src/bootstrap/ioc/providers/infra/s3.py) |
| [CollectorMediaClientFactory](src/infra/adapters/media_source/factory.py) | [MediaSourceProvider](src/bootstrap/ioc/providers/infra/media_source.py) |

### Настройки процессов

| Процесс | Обязательные секции помимо `logging` и `cockroach` |
| --- | --- |
| `api` | `elasticsearch`, `s3` для запросов и ссылок на файлы |
| `consumer` | `kafka`, `schema_registry` для приёма в Inbox |
| `commands` | Достаточно локального Inbox |
| `projections` | `elasticsearch` |
| `outbox` | `kafka`, `schema_registry` для публикации |
| `media` | `media_upload`, `collector`, `s3` |

Миграции могут загрузить только `load_config(CockroachSettings, "cockroach")`. Свойство `url` возвращает объект SQLAlchemy для `cockroachdb+asyncpg`. Локальные настройки `root` и `defaultdb` рассчитаны на отдельный контейнер CockroachDB Analytics в режиме `--insecure`. Для развёртывания укажите БД и пользователя Analytics.

Для Docker Compose скопируйте [.env.example](.env.example) в `.env` в корне репозитория. Это необязательно при стандартных портах. Команды just передают Compose существующие файлы `.dev.env` и `.env` в этом порядке. Значения из окружения оболочки имеют приоритет. При прямом запуске укажите `docker compose --env-file .env -f docker_compose/compose.yaml up -d --wait`.

В `.env` задаются параметры контейнеров и секреты. На хосте передайте секреты через окружение процесса. Пароль БД задаётся в `COCKROACH_PASSWORD`. Для Kafka передавайте вместе `KAFKA_SASL_USERNAME` и `KAFKA_SASL_PASSWORD`, для реестра — `SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO` в формате `пользователь:пароль`. Локальные контейнеры работают без этих значений. В TOML не записывайте секреты, включая учётные данные в URL. Файлы `.env`, `.dev.env` и `config/*.local.toml` исключены из Git и контекста сборки.

## Локальная инфраструктура

Нужны Docker Compose с поддержкой `include` и [just](https://github.com/casey/just). Команда `just` показывает список команд. [Compose Analytics](docker_compose/compose.yaml) управляет хранилищами сервиса.

| Сервис | Запуск | Остановка | С хоста | В сети Analytics |
| --- | --- | --- | --- | --- |
| CockroachDB | `just cockroach` | `just cockroach-down` | `127.0.0.1:26257` | `cockroach:26257` |
| Elasticsearch | `just elastic` | `just elastic-down` | `http://127.0.0.1:9200` | `http://elasticsearch:9200` |
| S3 (Moto) | `just s3` | `just s3-down` | `http://127.0.0.1:5000` | `http://s3:5000` |

Команды `just up`, `just ps`, `just logs` и `just down` работают только с Analytics. Для запуска Kafka и Schema Registry выполните `just up` в [discord-infrastructure](https://github.com/White-oxxxy/discord-infrastructure). Vector запускается отдельно командой `just vector-up`. Kafka и реестр доступны с хоста по адресам `127.0.0.1:9092` и `http://127.0.0.1:8081`, в общей сети — `kafka:29092` и `http://schema_registry:8081`.

В `kafka.bootstrap_servers` укажите массив адресов `host:port`. Локальные конфиги включают автоматическую регистрацию схем через `schema_registry.auto_register`. При предварительной публикации схем задайте `false`. Для подключения контейнера приложения к уже созданной сети инфраструктуры добавьте [messaging.yaml](docker_compose/messaging.yaml) вторым файлом Compose. Только в этом варианте приложение получает переменные аутентификации Kafka и реестра.

```sh
docker compose -f docker_compose/app.yaml -f docker_compose/messaging.yaml config -q
```

Для `just test-docker` и `just run-logs` клонируйте инфраструктуру рядом с Analytics или укажите её каталог в `DISCORD_INFRASTRUCTURE`. Тестовый контейнер подключается к общей сети `discord-shared`. При переименовании сети задайте одинаковый `DISCORD_NETWORK` в обоих проектах.

Команда `just sql` открывает SQL-консоль CockroachDB. [Веб-интерфейс](http://127.0.0.1:8080) доступен на порту 8080. Локальные CockroachDB и Moto хранят данные в памяти до остановки.

## Запуск приложения

`just run` запускает Uvicorn с фабрикой `bootstrap.app:create_app`. Фабрика и зависимости FastAPI и Uvicorn пока не добавлены.

`just app` собирает и запускает текущую точку входа [в контейнере](docker_compose/app.yaml). Она пишет одну запись и завершается. Команда `just app-down` останавливает только приложение. Файл TOML монтируется для чтения. Для своей копии задайте `ANALYTICS_CONFIG_FILE=../config/config.local.toml` в `.env`. Путь отсчитывается от `docker_compose/`. При подключении к локальным хранилищам из контейнера используйте адреса из столбца «В сети Analytics».

## Отправка логов в Kafka

Точка входа Analytics пока выводит одну запись о запуске и завершается. [Настройка structlog](src/infra/adapters/log/main.py) поддерживает Python logging и structlog с `log_type` равным `dev` или `analytic`.

| Команда | Результат |
| --- | --- |
| `CONFIG_PATH=config/config.local.toml uv run --locked discord-analytics` | Запуск с локальными настройками |
| `uv run --locked discord-analytics` | JSON в stdout по умолчанию |
| `just run-logs` | Отправка тестовой записи через Vector в Kafka |

В секции `[logging]` укажите `format = "console"` для терминала или `format = "json"` для Vector. Для отладки задайте `level = "DEBUG"`. Команда `just run-logs` использует штатный `config/config.toml` с JSON. Для приёма логов по протоколу Fluent выполните `just vector-up` в репозитории инфраструктуры. Там же задаются `KAFKA_LOG_TOPIC` и `VECTOR_PORT`.

## Elasticsearch

В секции `[elasticsearch]` задаются адрес `url`, индекс ленты `message_index` и префикс остальных проекций `analytics_prefix`. Ключ `ELASTICSEARCH_API_KEY` передаётся через окружение. Локальный контейнер работает без авторизации.

Ридеры доступны в `Scope.REQUEST` Dishka. При создании [AnalyticsProjectionHandler](src/infra/projections/handler.py) в `Scope.REQUEST` с сессией Inbox провайдеры записи создают недостающие индексы. Данные попадают в поиск после refresh. Для [статистики](src/application/ports/readers/statistics/reader.py) нужны поддержка Point in Time и скрипты Painless. В запросах с голосовыми метриками укажите подтверждённое время `data_as_of`.

## Kafka и Schema Registry

[KafkaBrokerFactory и SchemaRegistryClientFactory](src/infra/adapters/message_broker/factory.py) получают настройки из секций `kafka` и `schema_registry`. Если задана пара учётных данных Kafka, подключение использует SASL/PLAIN поверх TLS. Для Basic Auth реестра укажите URL с HTTPS.

В `[kafka]` задаются `bootstrap_servers`, `client_id`, `partitioner`, `enable_idempotence`, `acks` и `sasl_use_ssl`. Для непустых ключей маршрутизация требует CRC32 (`consistent_random` или `consistent`). Для публикации включите `enable_idempotence = true` и `acks = "all"` или `acks = -1`. При наличии логина и пароля требуется `sasl_use_ssl = true`.

Параметры пула и сессий `pool_pre_ping`, `hide_parameters` и `expire_on_commit` находятся в `[cockroach]`. Для миграций используется та же секция. Оставляйте `hide_parameters = true`, чтобы параметры запросов не попадали в сообщения SQLAlchemy.

[MessageBrokerProvider](src/bootstrap/ioc/providers/infra/message_broker.py) создаёт клиентов по первому запросу и закрывает их вместе с контейнером Dishka. Внутри одного приложения запросы используют общий `KafkaBroker`, `AsyncSchemaRegistryClient` и `SchemaRegistryCodec` с кешем сериализаторов.

- В процессе `outbox` получите `OutboxProcessor` в `Scope.REQUEST` и вызовите `await processor.process_next()`. Процессор выбирает маршрут, адаптер кодирует событие в Protobuf и ждёт подтверждения Kafka.
- В `consumer` получите `SchemaRegistryCodec` и `KafkaBroker`, зарегистрируйте подписки и вызовите `await broker.start()`. [Пример обмена](tests/integration/infra/test_kafka.py) использует отдельный контейнер для каждого процесса.

## Protobuf

Сборка 1.9.0 добавляет необязательный `banner_hash` в [снимок глобального профиля](src/infra/adapters/message_broker/integration_events/discord_profile.py). [Контрактные тесты](tests/contract/test_guild_directory.py) проверяют приём снимков с баннером и без него, а также чтение записей Inbox предыдущей версии. Серверный баннер остаётся в снимке участника.

Сборка 1.8.0 добавляет входные контракты [журнала членства и ролей](src/infra/adapters/message_broker/integration_events/guild_history.py) и [покрытия](src/infra/adapters/message_broker/integration_events/history_coverage.py). [Валидатор Inbox](src/infra/adapters/inbox_outbox/history_validator.py) проверяет версии и границы интервалов. Дата записи в журнале берётся из `occurred_at` или исходного `observed_at`. Повторная обработка сохраняет её. Обработчики журнала, проекции и расчёт статистики по поправкам остаются в плане.

Сборка 1.7.0 добавляет восемь входных контрактов Guild Directory. [Глобальные профили](src/infra/adapters/message_broker/integration_events/discord_profile.py) и [роли](src/infra/adapters/message_broker/integration_events/guild_role.py) имеют отдельные топики. [Членство](src/infra/adapters/message_broker/integration_events/guild_member.py) и [статус сверки](src/infra/adapters/message_broker/integration_events/guild_member_sync.py) передаются по ключу `guild_id`. [Тесты Kafka](tests/integration/infra/test_kafka.py) проверяют порядок доставки на трёх партициях.

[Снимок и удаление канала Guild Directory](src/infra/adapters/message_broker/integration_events/guild_channel.py) зарегистрированы только для приёма. Топик `discord.guilddirectory.channels.v1` использует ключ `guild_id:channel_id`. [Контрактные тесты](tests/contract/test_guild_channel.py) проверяют кодирование Protobuf, преобразование в сообщение Inbox и запрет публикации через Outbox. Обработчик локального каталога предстоит реализовать.

Для всех 17 команд наблюдений Analytics используются 14 контрактов наблюдений Collector версии 1. [Обработчик голоса](src/infra/adapters/observations/voice.py) различает изменение состояния, сверку и разрыв наблюдения. [Обработчик Stage](src/infra/adapters/observations/stage.py) различает запуск, обнаружение идущего эфира, обновление темы и завершение.

[Обработчик реакций](src/infra/adapters/observations/reaction.py) принимает добавление, снятие, очистку всех реакций или одного эмодзи и полный снимок активных реакций. Для снимка обязательны `source=reconciliation`, `complete=true` и уникальные ключи реакций.

Четыре контракта описывают сообщения. [Обработчик Inbox](src/infra/adapters/observations/message.py) принимает создание через Gateway и снимок из истории (`message.observed`), правку (`message.updated`), одиночное и массовое удаление (`message.deleted` и `messages.bulk_deleted`). Все типы сообщений сервера учитываются, включая системные. При первом подключении записи ленты в существующий индекс добавляются недостающие поля `message_type` и `author_is_bot`. Для этого роли записи нужны права на изменение маппинга. Старые документы читаются без этих признаков.

[Мапперы Inbox и Outbox](src/infra/adapters/inbox_outbox/mappers.py) проверяют тип и версию контракта, а для Outbox также разрешение на публикацию. [MessageCommandFactory](src/infra/adapters/observations/factory.py) передаёт событие [валидатору](src/infra/adapters/observations/validator.py) и выбирает метод [конвертора Adaptix](src/infra/adapters/observations/convertor.py).

Для публикации [OutboxProcessor](src/infra/adapters/inbox_outbox/processors/outbox.py) получает [KafkaEventRouter](src/infra/adapters/message_broker/routing.py) через Dishka. Маршрут и поля ключа заданы в `events.lock`. Уведомления проекций идут в `discord.analytics.activity.v1`, подтверждения файлов — в `discord.analytics.media.v1`, события Core — в `discord.core.events.v1`. В [каталоге](src/infra/adapters/message_broker/protobuf/events.lock) также указаны входные топики Collector и Guild Directory. Воркеры приёма остаются отдельным этапом.

Исходники схем Kafka и каталог событий находятся в [discord-contracts](https://github.com/White-oxxxy/discord-contracts). Analytics использует готовый [дескриптор](src/infra/adapters/message_broker/protobuf/events.pb). В [events.lock](src/infra/adapters/message_broker/protobuf/events.lock) зафиксированы версия сборки, SHA-256 и каталог. Для сборки, запуска и тестов сервиса достаточно этих файлов. Компилятор Protobuf и соседний репозиторий нужны только при обновлении или сверке с исходниками.

| Команда | Назначение |
| --- | --- |
| `just contract` | Автономно проверить дескриптор, регистрацию событий и сериализацию с тестовым реестром |
| `just check-contracts` | Сравнить оба файла с выбранной ревизией исходников и выполнить `just contract` |
| `just update-contracts` | Проверить совместимость с установленной версией, обновить оба файла и выполнить `just contract`. При ошибке тестов восстановить прежние файлы |

Для сверки или обновления выберите нужную ревизию в `../discord-contracts`. Другой путь можно указать в `DISCORD_CONTRACTS`. После обновления добавьте `events.pb` и `events.lock` в один коммит вместе с изменениями адаптеров.

[Карта событий](src/infra/adapters/inbox_outbox/convertors/contracts.py) определяет входящие и исходящие типы Analytics. Кодек получает классы сообщений из дескриптора при выполнении. Inbox и Outbox сохраняют данные в JSON.

## Хранение медиа

Проверьте секцию `[s3]` в локальном TOML и добавьте `[collector]` с адресом файлов Collector. Пример для запуска Analytics с хоста использует Moto и условный адрес Collector. Бакет нужно создать отдельно.

```toml
[s3]
bucket = "media"
region = "us-east-1"
endpoint_url = "http://127.0.0.1:5000"
signature_version = "s3v4"

[collector]
url = "https://collector.example/media/"
timeout_seconds = 30
follow_redirects = false
trust_env = false
```

Клиент S3 использует стандартные источники учётных данных AWS, включая профиль, роль или переменные `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` и `AWS_SESSION_TOKEN`. Хранилище должно поддерживать условное создание объекта с `If-None-Match: *`.

[Процессор загрузки](src/infra/adapters/media_files/processor.py) запрашивает файл по относительному пути `{capture_id}` с исходным `Content-Type`. При наличии `COLLECTOR_MEDIA_TOKEN` адаптер передаёт Bearer-токен. В секции `[media_upload]` задаются срок захвата задачи в секундах (`lease_seconds`), число попыток (`max_attempts`), начальная и максимальная задержки (`retry_seconds`, `max_retry_seconds`). Обработчик `MediaStaged` регистрирует задачу в `media_files`. Запуск фоновых процессов пока не подключён.

## CockroachDB

[DatabaseProvider](src/bootstrap/ioc/providers/infra/database.py) получает движок и `async_sessionmaker` от фабрик один раз на контейнер приложения. Каждому HTTP-запросу или вызову обработчика очереди нужен отдельный контекст `async with app() as request`. В нём процессор, обработчик команды, EventStore, Inbox и Outbox используют одну `AsyncSession`.

Границы транзакции задаёт вызывающий код через `TransactionalManager.transaction()`. При выходе из контекста запроса Dishka закрывает сессию, незавершённая транзакция откатывается. При закрытии приложения провайдер вызывает `engine.dispose()`. Для параллельной обработки открывайте отдельный контекст для каждой задачи.

[CockroachEngineFactory и CockroachSessionFactory](src/infra/db/factory.py) можно использовать без Dishka. В таком случае вызывающий код закрывает сессии и освобождает пул соединений.

### Миграции CockroachDB

[Окружение Alembic](src/infra/db/migrations/env.py) использует только секцию `[cockroach]` из `CONFIG_PATH` (по умолчанию `config/config.toml`) и пароль из `COCKROACH_PASSWORD`. Запускайте миграции один раз от имени роли миграций перед запуском реплик. В образе Analytics из каталога `/app` доступна команда `alembic upgrade head`.

Для пустой базы запустите `just cockroach`, затем `just migrate`. [Ревизия 0001](src/infra/db/migrations/versions/0001_initial_analytics_schema.py) создаёт семь таблиц, типы статусов, ограничения и индексы. База должна существовать до запуска Alembic.

| Команда | Действие |
| --- | --- |
| `just current` | Показать ревизию подключённой базы |
| `just history` | Показать историю ревизий |
| `just revision "add media index"` | Сравнить таблицы с моделями SQLAlchemy и создать файл в [versions](src/infra/db/migrations/versions/) |
| `just migrate` | Применить ревизии до `head` |
| `just downgrade` | Откатить одну ревизию. Откат `0001` удаляет все семь таблиц и их данные |
| `uv run --locked alembic check` | Проверить, видит ли автогенерация изменения схемы |

Проверяйте сгенерированные операции перед применением, особенно частичные индексы, CHECK и значения ENUM. [Диалект миграций](src/infra/db/migrations/dialect.py) читает внешние ключи по отдельным таблицам, уточняет типы по `crdb_sql_type` и учитывает стандартную сортировку NULL в CockroachDB.

#### Переход с SQL-миграций

Для существующей базы без истории Alembic сделайте резервную копию, остановите запись и обработку очередей. Примените только недостающие [SQL-миграции](src/infra/db/migrations/legacy/) по порядку, выполняя операторы в отдельных транзакциях.

1. [001](src/infra/db/migrations/legacy/001_event_version.sql) задаёт версию контракта для Inbox и Outbox.
2. [002](src/infra/db/migrations/legacy/002_active_queues.sql) добавляет индексы активных очередей.
3. [003](src/infra/db/migrations/legacy/003_media_uploads.sql) расширяет `media_files`. Старые записи попадут в очередь после получения соответствующего `MediaStaged` с идентификатором копии Collector.
4. [004](src/infra/db/migrations/legacy/004_inbox_subscriptions.sql) сохраняет статусы, относит события активности Analytics к `projection`, остальные записи к `command` и заменяет уникальность `event_id` на `(subscription, event_id)`.

Сверьте все семь таблиц, типы, ограничения и индексы с ревизией `0001`. Только для совпадающей схемы выполните один раз следующие команды. `stamp` записывает номер ревизии без проверки и создания таблиц.

```bash
uv run --locked alembic stamp 0001
just migrate
uv run --locked alembic check
```

После проверки запустите новую версию процессов.

## Тесты

Нужны Python 3.15.1 и uv. Для интеграционных тестов Testcontainers запускает временные CockroachDB, Kafka, Schema Registry, Elasticsearch и Moto. Тесты CockroachDB работают в отдельных схемах. Тесты Alembic создают и удаляют временные базы, поэтому пользователю тестового кластера нужны соответствующие права.

| Команда | Что запускает |
| --- | --- |
| `just unit` | Модульные тесты без Docker |
| `just contract` | Контрактные тесты Protobuf без Docker |
| `just integration` | Интеграционные тесты через Testcontainers |
| `just test` | Весь набор с покрытием кода |
| `just test-docker` | Весь набор в Docker Compose, без локального Python и uv |

Без just можно выполнить `uv run --locked pytest --cov=src`. Для запуска в Compose сначала поднимите Kafka и Schema Registry в `discord-infrastructure`, затем выполните `docker compose -f docker_compose/tests.yaml run --build --rm tests` в Analytics.
