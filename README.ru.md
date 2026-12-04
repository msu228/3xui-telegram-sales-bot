# 3x-ui Telegram Sales Bot

[English](README.md) | **Русский**

**Версия на PostgreSQL** · Активная разработка (`main`).

Самостоятельно разворачиваемый Telegram-бот для управления VPN-подписками 3x-ui, промо-доступом и продлением премиума через Telegram Stars. Написан на Python с использованием aiogram 3.

Основные сценарии проверены вручную на небольшой установке. Массовая эксплуатация и нагрузочное тестирование ещё предстоят.

## Возможности

- Промо-доступ, одноразовый пробный премиум, ссылки подписок и QR-коды.
- Продление премиума с независимым начислением срока и трафика.
- Журнал платежей, сверка операций и возвраты Stars.
- Поддержка через Telegram, модерация и антифлуд.
- Статистика пользователей и история изменений подписок.
- Настраиваемые инструкции для клиентов и параметры подключения DNS-туннеля.
- Хранение данных в PostgreSQL и однократный импорт JSON.
- Централизованное редактирование интерфейса в `texts.py`.
- Рассылки с предпросмотром, подтверждением и отчётом об ошибках доставки; получатели включают известных боту пользователей и управляемых клиентов панели.

## Структура проекта

| Файл | Назначение |
| --- | --- |
| `bot.py` | Обработчики Telegram, интеграция с панелью и бизнес-логика |
| `texts.py` | Названия кнопок и шаблоны сообщений |
| `storage.py` | PostgreSQL и импорт старых данных |
| `requirements-postgres.txt` | Зависимость драйвера PostgreSQL |

## Требования

- Linux, Python 3.10+, PostgreSQL и токен Telegram-бота от @BotFather.
- Работающая панель 3x-ui с bearer API-токеном и совместимыми методами управления клиентами. HTTPS-сертификаты должны быть доверенными для Python requests.
- Настроенные промо- и премиум-инбаунды, публичный адрес подписок.

## Установка

```bash
git clone --branch main https://github.com/msu228/3xui-telegram-sales-bot.git /root/xui-bot
cd /root/xui-bot
python3 -m venv venv
source venv/bin/activate
python -m pip install 'aiogram>=3,<4' requests 'qrcode[pil]'
python -m pip install -r requirements-postgres.txt
```

Диапазоны версий зависимостей приведены как отправная точка, а не проверенный lockfile.

### Конфигурация

Создайте `/root/xui-bot/secrets.env` через `vim`, ограничьте права командой `chmod 600 secrets.env` и замените все примеры своими значениями:

```dotenv
BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN
API_TOKEN=YOUR_3X_UI_API_TOKEN
XUI_API_URL=https://panel.example.com/YOUR_PANEL_PATH
XUI_PUBLIC_URL=https://subscriptions.example.com
SUPPORT_ADMIN_ID=123456789
MANUAL_FILE_PATH=/root/xui-bot/manual.pdf
RESOLVERS_FILE_PATH=/root/xui-bot/resolvers.txt
PROCESSED_PAYMENTS_FILE=/root/xui-bot/processed_stars_payments.json
CONTACT_EMAIL=support@example.com
CONTACT_SIMPLEX=YOUR_CONTACT
DNS_TUNNEL_SERVER=YOUR_DNS_SERVER
DNS_TUNNEL_PASSWORD=YOUR_DNS_PASSWORD
DATABASE_URL=postgresql://xui_bot:YOUR_PASSWORD@127.0.0.1:5432/xui_bot
```

Файлы инструкции и резолверов необходимо подготовить самостоятельно. Бот выдаёт параметры DNS-туннеля, но не разворачивает его сервер.

Перед запуском отредактируйте `bot.py`:

- `INBOUND_IDS`, `PREMIUM_INBOUND_IDS` — ID ваших инбаундов.
- `GROUP_PROMO`, `GROUP_PREMIUM`, `PROMO_LIMIT_IP`, `PREMIUM_LIMIT_IP` — группы и ограничения IP.
- `PREMIUM_INITIAL_DAYS`, `PREMIUM_RENEW_DAYS`, `PREMIUM_TOTAL_GB`, `STARS_RENEW_PRICE`, `RENEW_REQUIRES_STARS` — параметры пробного периода, продления и оплаты. Несмотря на название, `PREMIUM_TOTAL_GB` задаётся в байтах. Проверьте тестовую цену перед приёмом платежей.
- Замените путь подписки `/pablodirov/` на собственный и проверьте ссылки и сообщения, специфичные для установки.

Дополнительные переменные окружения: `IDENTITY_USERS_FILE`, `TRIAL_USERS_FILE`, `BANNED_USERS_FILE`, `SUBSCRIPTION_AUDIT_FILE`, `XUI_CLIENT_UPDATE_PATH` (по умолчанию `/panel/api/clients/update/{email}`).

### PostgreSQL

До первого запуска создайте отдельную пустую БД с владельцем без прав суперпользователя:

```bash
sudo -u postgres psql
```

```sql
CREATE ROLE xui_bot LOGIN;
\password xui_bot
CREATE DATABASE xui_bot OWNER xui_bot;
\q
```

Укажите `DATABASE_URL` в `secrets.env`. Специальные символы пароля в URL необходимо кодировать. Проверьте подключение:

```bash
psql -h 127.0.0.1 -U xui_bot -d xui_bot -W
```

### Запуск

Для проверки запустите `venv/bin/python bot.py`, предварительно остановив другой экземпляр бота. Для постоянной работы создайте `/etc/systemd/system/xui-bot.service`:

```ini
[Unit]
Description=3x-ui Telegram Sales Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/root/xui-bot
ExecStart=/root/xui-bot/venv/bin/python /root/xui-bot/bot.py
Restart=on-failure
RestartSec=5
UMask=0077

[Install]
WantedBy=multi-user.target
```

Пример соответствует существующей установке от root. Для эксплуатации предпочтителен отдельный непривилегированный пользователь с соответствующими путями.

```bash
systemctl daemon-reload
systemctl enable --now xui-bot
journalctl -u xui-bot -f -o cat
```

## Команды

| Команда пользователя | Назначение |
| --- | --- |
| `/start` | Главное меню и подписки |
| `/myid` | Telegram ID |
| `/mypayments` | История платежей и их ID |
| `/support`, `/cancel` | Открыть или закрыть сеанс поддержки |

| Команда администратора | Назначение |
| --- | --- |
| `/admin` | Меню администратора |
| `/users [all\|promo\|premium\|expired] [PAGE]` | Список VPN-пользователей |
| `/stats` | Общая статистика |
| `/userinfo ID`, `/history ID` | Данные пользователя и история подписок |
| `/changes [all\|panel\|payment\|grant] [PAGE]` | История изменений |
| `/grant ID DAYS GB` | Начисление дней и ГиБ премиума |
| `/grantdays ID DAYS`, `/grantgb ID GB` | Независимое продление срока или трафика |
| `/payments`, `/pending` | Журнал платежей и незавершённые операции |
| `/payment CHARGE_ID` | Детали платежа |
| `/reconcile CHARGE_ID` | Сверка операции с панелью без повторного начисления |
| `/refund CHARGE_ID confirm` | Возврат Stars без автоматического отзыва доступа |
| `/ban ID`, `/unban ID` | Ограничение доступа к боту |
| `/mute ID`, `/unmute ID` | Модерация поддержки |
| `/banvpn ID`, `/unbanvpn ID`, `/banlist` | VPN-баны и список ограничений |
| `/broadcast TEXT` | Предпросмотр и подтверждение рассылки |

## Работа с панелью

3x-ui остаётся источником актуальных данных подписок. Продление существующего премиума рассчитано на сохранение идентификаторов клиента и ссылок подписки без пересоздания клиента.

Примерно каждые пять минут бот сравнивает снимки профилей `tg_` и `prem_`: лимиты, сроки, принадлежность к инбаундам и другие отслеживаемые параметры. Расход и сброс трафика, ручное включение и выключение клиентов периодическим аудитом не отслеживаются. Изменения, отменённые между сканированиями, могут остаться незамеченными.

Перед эксплуатацией проверьте промо, пробный доступ, продление, поддержку, модерацию и сверку платежей на тестовом аккаунте. Не добавляйте токены, пользовательские данные и резервные копии в Git. Делайте отдельные бэкапы панели 3x-ui.

## Миграция с JSON

1. Остановите старого бота и сохраните код, конфигурацию и все JSON-журналы.
2. Установите новый код и зависимости в существующее виртуальное окружение.
3. Укажите `DATABASE_URL` и проверьте пути старых файлов до первого запуска. Отсутствующие файлы импортируются как пустые и помечаются импортированными.
4. Запустите бота и проверьте журнал импорта. Каждый журнал импортируется однократно в отдельной транзакции; исходные файлы сохраняются.
5. Проверьте `/users`, `/history`, `/payments`, `/stats`, предпросмотр рассылки и `/start` с неадминского аккаунта.

После новых операций нельзя просто вернуться к старым JSON без экспорта и сверки актуальной БД. Автоматического отката на JSON нет.

## Структура БД

| Таблица | Содержимое |
| --- | --- |
| `bot_users` | Telegram-пользователи |
| `bot_payments` | Журнал платежей |
| `bot_trials` | Пробные периоды |
| `bot_bans` | Записи модерации |
| `bot_audit` | Снимки подписок и события |
| `bot_imports` | Отметки однократного импорта |
| `bot_schema` | Версия схемы |

Пять таблиц данных используют текстовые ключи и JSONB. Это переходная схема, а не нормализованная БД веб-приложения. Бот кеширует записи и использует advisory lock PostgreSQL для защиты от запуска нескольких экземпляров. Не изменяйте таблицы сторонними приложениями во время работы бота. Автоматического переподключения к БД нет; при потере соединения может потребоваться перезапуск.

## Резервное копирование и восстановление

Создание дампа в формате Custom не требует остановки бота:

```bash
mkdir -p /root/backups/xui-bot
chmod 700 /root/backups/xui-bot
umask 077
sudo -u postgres pg_dump -Fc xui_bot > /root/backups/xui-bot/manual.dump
pg_restore -l /root/backups/xui-bot/manual.dump
```

Перед восстановлением остановите бота, проверьте дамп и сохраните текущее состояние БД. Команда заменяет объекты и данные, содержащиеся в дампе.

```bash
systemctl stop xui-bot
sudo -u postgres pg_restore --clean --if-exists --single-transaction --exit-on-error -d xui_bot < /root/backups/xui-bot/manual.dump
# Проверьте восстановленные данные перед запуском.
systemctl start xui-bot
```

Рекомендуется ежедневный systemd timer на 04:00, хранение копий 14 дней, проверка архивов и хранение копий вне сервера. Автоматизация бэкапов настраивается отдельно и пока не включена в репозиторий. Дамп БД не содержит клиентов панели, паролей ролей, кода бота и секретов.

## Кастомизация и ограничения

Редактируйте `texts.py` для изменения русскоязычного интерфейса. Сохраняйте плейсхолдеры форматирования; после изменения названий кнопок попросите пользователей отправить `/start`.

Telegram может отклонять рассылки пользователям, которые не запускали или заблокировали бота. Возврат платежа автоматически не отзывает VPN-доступ. Сайт, реферальная программа, внешние платёжные системы и поддержка Remnawave пока не реализованы.

Для установки без БД доступна архивная версия [v1.0.0](https://github.com/msu228/3xui-telegram-sales-bot/releases/tag/v1.0.0).

## Лицензия

См. файл `LICENSE` в репозитории.
