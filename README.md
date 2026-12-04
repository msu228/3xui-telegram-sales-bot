# PostgreSQL migration

Stop the old bot before backing up its files and importing. Keep the original JSON and code. Use a dedicated empty database owned by a non-superuser role. The bot imports each of five journals once, transactionally per journal, and logs counts. Existing files are not changed. Check configured paths before first launch; absent files are treated as empty and marked imported. Do not start with missing backups. No SQLite or JSON runtime fallback. Old menu label history is intentionally not imported.

Install psycopg[binary] in the same Python environment as the bot. Set DATABASE_URL in secrets.env (URL-encode special password characters). Keep existing variables, including PROCESSED_PAYMENTS_FILE for import. Example: postgresql://xui_bot:PASSWORD@127.0.0.1:5432/xui_bot

The tables bot_users, bot_payments, bot_trials, bot_bans and bot_audit use key/payload JSONB to preserve existing formats. This is a transitional schema, not a normalized website schema. One bot process owns an advisory lock; do not write to these tables from other services while it runs, as it caches records. Database connection loss requires restarting the process; no automatic reconnect. Audit still uses snapshots and event arrays. The panel remains authoritative for subscriptions. Back up PostgreSQL regularly with pg_dump.

After first start verify import logs, /users, /stats, /history, /payments, /broadcast preview and /start from a non-admin account. Test delivery and cancel. If rolling back before new operations, restore old code and untouched JSON. After new operations, export current DB data before rollback or changes will be lost. Do not restore an old payment journal after real payments.
