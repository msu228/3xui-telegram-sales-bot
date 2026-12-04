# 3x-ui Telegram Sales Bot

**English** | [Русский](README.ru.md)

**PostgreSQL Edition** · Active development (`main`).

Core workflows have been manually tested on a small deployment. Broad production and load testing are still pending.

A self-hosted Telegram bot for managing 3x-ui VPN subscriptions, promo access and premium renewals through Telegram Stars. Built with Python and aiogram 3.

## Features

- Promo access, one-time premium trial, subscription links and QR codes.
- Premium renewal with independent time and traffic grants.
- Payment journal, reconciliation and refunds.
- Telegram support, moderation and anti-flood controls.
- User statistics and subscription change history.
- Configurable client instructions and DNS tunnel connection details.
- PostgreSQL persistence and one-time JSON migration.
- Centralized interface strings in `texts.py`.
- Broadcast preview, confirmation and delivery failure reporting; recipients include known users and managed panel clients.

## Project layout

| File | Purpose |
| --- | --- |
| `bot.py` | Telegram handlers, panel integration and business logic |
| `texts.py` | Interface labels and message templates |
| `storage.py` | PostgreSQL persistence and legacy imports |
| `requirements-postgres.txt` | PostgreSQL driver dependency |

## Requirements

- Linux server (systemd examples below), Python 3.10+, PostgreSQL and a Telegram bot token from @BotFather.
- A running 3x-ui panel with a bearer API token and compatible client-management endpoints. HTTPS certificates must be trusted by Python requests.
- Configured promo and premium inbounds and a public subscription endpoint.

## Installation

```bash
git clone --branch main https://github.com/msu228/3xui-telegram-sales-bot.git /root/xui-bot
cd /root/xui-bot
python3 -m venv venv
source venv/bin/activate
python -m pip install 'aiogram>=3,<4' requests 'qrcode[pil]'
python -m pip install -r requirements-postgres.txt
```

The dependency ranges above are suggested starting points, not a tested lockfile.

### Configuration

Create `/root/xui-bot/secrets.env` with `vim` and restrict access (`chmod 600 secrets.env`). Replace all example values:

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

The manual and resolver files are deployment-specific; provide your own. The DNS tunnel feature distributes configured connection details; it does not deploy a tunnel server.

Edit `bot.py` before starting:

- `INBOUND_IDS`, `PREMIUM_INBOUND_IDS`: replace the bundled IDs with your own.
- `GROUP_PROMO`, `GROUP_PREMIUM`, `PROMO_LIMIT_IP`, `PREMIUM_LIMIT_IP`: configure groups and IP limits.
- `PREMIUM_INITIAL_DAYS`, `PREMIUM_RENEW_DAYS`, `PREMIUM_TOTAL_GB`, `STARS_RENEW_PRICE`, `RENEW_REQUIRES_STARS`: configure trial, renewal and payment policy. Despite its name, `PREMIUM_TOTAL_GB` is expressed in bytes. Review the bundled test price before accepting payments.
- Replace the hard-coded `/pablodirov/` subscription path with your actual public subscription path. Review deployment-specific links and messages.

Optional environment variables: `IDENTITY_USERS_FILE`, `TRIAL_USERS_FILE`, `BANNED_USERS_FILE`, `SUBSCRIPTION_AUDIT_FILE` and `XUI_CLIENT_UPDATE_PATH` (default `/panel/api/clients/update/{email}`).

### Running

Test interactively with `venv/bin/python bot.py` (stop any existing instance first). For persistent operation, create `/etc/systemd/system/xui-bot.service`:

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

This example follows the existing root-based layout; a dedicated unprivileged service account with adjusted paths is preferable for production.

```bash
systemctl daemon-reload
systemctl enable --now xui-bot
journalctl -u xui-bot -f -o cat
```

## Commands

| User command | Purpose |
| --- | --- |
| `/start` | Main menu and subscriptions |
| `/myid` | Telegram ID |
| `/mypayments` | Payment history and charge IDs |
| `/support`, `/cancel` | Open or close support session |

| Administrator command | Purpose |
| --- | --- |
| `/admin` | Admin menu |
| `/users [all\|promo\|premium\|expired] [PAGE]` | VPN users |
| `/stats` | Overview |
| `/userinfo ID`, `/history ID` | User details and subscription history |
| `/changes [all\|panel\|payment\|grant] [PAGE]` | Audit history |
| `/grant ID DAYS GB` | Grant premium days and GiB |
| `/grantdays ID DAYS`, `/grantgb ID GB` | Extend one limit independently |
| `/payments`, `/pending` | Payment journal and unresolved operations |
| `/payment CHARGE_ID` | Payment details |
| `/reconcile CHARGE_ID` | Verify a pending operation against the panel, without reapplying it |
| `/refund CHARGE_ID confirm` | Refund Stars; does not revoke VPN access |
| `/ban ID`, `/unban ID` | Bot access moderation |
| `/mute ID`, `/unmute ID` | Support moderation |
| `/banvpn ID`, `/unbanvpn ID`, `/banlist` | VPN moderation and ban list |
| `/broadcast TEXT` | Preview and confirm a broadcast |

## Operational notes

3x-ui remains authoritative for live subscriptions. Existing premium renewals are designed to preserve client identity and subscription links rather than recreate clients. Audit snapshots run approximately every five minutes and track net changes to managed `tg_` and `prem_` profiles, including limits, expiry and inbound membership. Traffic consumption, counter resets and manual enable/disable changes are not tracked by the periodic audit. Changes reverted between scans may be missed.

Test promo access, trial access, renewal, support, moderation and payment reconciliation on a test account before production. Keep tokens, runtime data and backups out of Git. Back up the 3x-ui panel separately.

## PostgreSQL setup

Before starting the bot, create a dedicated empty database with a non-superuser owner:

```bash
sudo -u postgres psql
```

```sql
CREATE ROLE xui_bot LOGIN;
\password xui_bot
CREATE DATABASE xui_bot OWNER xui_bot;
\q
```

Set `DATABASE_URL` in `secrets.env`; URL-encode special characters in the password. Verify access with `psql -h 127.0.0.1 -U xui_bot -d xui_bot -W`.

## Migrating from JSON storage

1. Stop the old service and back up the code, configuration and all JSON journals.
2. Install the new code and dependencies in the existing virtual environment.
3. Set `DATABASE_URL` and verify all legacy file paths before first launch. Missing files are imported as empty and marked imported.
4. Start the bot and inspect import logs. Each journal is imported once in its own transaction; originals are preserved.
5. Verify `/users`, `/history`, `/payments`, `/stats`, broadcast preview and `/start` from a non-admin account.

Do not restore old JSON after new operations without exporting and reconciling the current database. There is no automatic JSON fallback.

## Database layout

| Table | Contents |
| --- | --- |
| `bot_users` | Telegram identities |
| `bot_payments` | Payment journal |
| `bot_trials` | Trial records |
| `bot_bans` | Moderation records |
| `bot_audit` | Subscription snapshots and events |
| `bot_imports` | One-time migration markers |
| `bot_schema` | Schema version |

The five data tables use text keys and JSONB payloads. This is a transitional schema, not a normalized web application database. The bot caches records and uses a PostgreSQL advisory lock to prevent multiple instances. Do not write to its tables from external applications while it runs. There is no automatic database reconnection; restart the bot after connection loss if necessary.

## Backups and recovery

Create a custom-format dump (the bot can remain online):

```bash
mkdir -p /root/backups/xui-bot
chmod 700 /root/backups/xui-bot
umask 077
sudo -u postgres pg_dump -Fc xui_bot > /root/backups/xui-bot/manual.dump
pg_restore -l /root/backups/xui-bot/manual.dump
```

To restore into the existing database, stop the bot first. This replaces backed-up objects and their data; verify the dump and preserve the current database before proceeding.

```bash
systemctl stop xui-bot
sudo -u postgres pg_restore --clean --if-exists --single-transaction --exit-on-error -d xui_bot < /root/backups/xui-bot/manual.dump
# Verify restored data before restarting.
systemctl start xui-bot
```

Recommended: a daily systemd timer at 04:00, 14-day retention, archive validation and off-server copies. Backup automation is deployment configuration, not bundled in the repository. A database dump does not include panel clients, role passwords, bot code or secrets.

## Customization and limitations

Edit `texts.py` to customize the Russian interface. Keep formatting placeholders intact and ask users to send `/start` after changing reply keyboard labels. Telegram may reject broadcasts to users who never started or have blocked the bot. Refunds do not revoke access automatically. Website integration, referrals, external payment providers and Remnawave support are not implemented yet.

For a database-free deployment see [v1.0.0](https://github.com/msu228/3xui-telegram-sales-bot/releases/tag/v1.0.0).

## License

See the repository’s `LICENSE` file.
