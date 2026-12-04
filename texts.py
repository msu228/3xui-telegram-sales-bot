# -*- coding: utf-8 -*-
# Меняйте значения, не имена констант. Поля {0}, {1} и т. д. — подстановки.
# Для буквальных фигурных скобок в форматируемых шаблонах: {{ и }}.

TERMS_NOTICE = (
    'Пользуясь любыми услугами, вы соглашаетесь с условиями (см. Инфо).\n'
)

MENU_SUBS = '📊 Мой кабинет'

BUTTON_MY_SUB = 'Посмотреть подписки'

BUTTON_RENEW_PREMIUM_1M = 'Продлить премиум'

MENU_TARIFFS = '🛒 Тарифы и доступ'

BUTTON_GET_PROMO = '🎁 Промо-доступ'

BUTTON_GET_PREMIUM = '💎 Пробный премиум'

BUTTON_RENEW_PREMIUM_1M_2 = '⭐ Купить / продлить на 30 дней'

BUTTON_SHOW_INFO = 'ℹ️ Инфо'

MENU_TOOLS = '🛠 Халявные плюшки'

BUTTON_GET_DNS_TUNNEL = '🌐 DNS-туннель'

BUTTON_GET_MANUAL = '📘 Руководство'

MENU_SUPPORT = '💬Инфо и Поддержка'

BUTTON_SUPPORT_OPEN = '✉️ Написать администратору'

BUTTON_SHOW_CONTACTS = '📬 Контакты'

BUTTON_SHOW_INFO_2 = 'ℹ️ Условия'

SECTION_KEYBOARD_INLINEKEYBOARDBUTTON = '« Главное меню'

SECTION_REPLY_ANSWER = 'Меню обновлено. Если кнопки устарели, отправьте /start.'

SECTION_CALLBACK_EDIT_TEXT = 'Главное меню'

SHOW_MY_PAYMENTS_ANSWER = 'В журнале нет платежей, привязанных к вашему аккаунту. Если платили раньше, обратитесь в поддержку.'

SHOW_MY_PAYMENTS_ANSWER_2 = (
    'ID платежа: {0}\n'
    'Дата: {1}\n'
    'Сумма: {2} Stars\n'
    'Статус: {3}'
)

PAYMENT_HELP_ANSWER = (
    'Для запроса возврата скопируйте ID платежа из /mypayments и отправьте его в поддержку вместе с причиной. Не отправляйте ссылку подписки.\n'
)

PAYMENT_HELP_ANSWER_2 = 'Написать администратору: /support'

GET_CONTACTS_TEXT = (
    '📬 **Контакты:**\n'
    '\n'
    '• **Email:** `{0}`\n'
    '• **SimpleX:** {1}'
)

GET_TARIFFS_INFO_TEXT = '**бесплатно (тестовый режим без списания звёзд)**'

GET_TARIFFS_INFO_TEXT_2 = (
    'ℹ️ **Информация о сервисе и условиях:**\n'
    '\n'
    '• **Формат работы:** сервис предоставляется **As Is** («как есть»), без каких-либо гарантий и SLA.\n'
    '• **Запрещено:**\n'
    ' 1) Нарушение законодательства страны Вашего пребывания и стран, где расположены сервера, спам, DoS-атаки. \n'
    '2) Скачивание и раздача защищенного авторским правом контента через подключения, кроме тех, где разрешено явно.\n'
    '3) Использование сервиса в коммерческих целях, публичных VPN/proxy, создание чрезмерно высокой нагрузки/объемов трафика без разрешения админа.\n'
    '• Нарушения могут привести к бану без компенсации.\n'
    '\n'
    '• **Характер проекта:** проект некоммерческий — донаты ставят целью отбить затраты на инфраструктуру. За донаты live-женскими нюдсами можно получить халявный вечный премиум\n'
    '• **Безопасность оплаты звёздами:** платить Telegram Stars безопасно, т.к. экстремист — Пабло, а не его телеграм.\n'
    '\n'
    '1️⃣ **Промо-доступ:**\n'
    '• Трафик: Безлимит | Устройства: До {0} IP одновременно\n'
    '\n'
    '2️⃣ **Премиум:**\n'
    '• Пробный премиум — **бесплатно (0 ⭐)** на **{1} дня** с лимитом **1 ТБ** (или синхронизация, если аккаунт уже создан)\n'
    '• Продление премиума — продлевает на **+{2} дней**, увеличивает общий лимит на **1 ТБ**, сохраняя уже использованный трафик ({3})\n'
    '• Устройства: До {4} IP одновременно\n'
    '\n'
    '3️⃣ **DNS-туннель (free):**\n'
    '• Резервный канал связи для мессенджеров при жёстких ограничениях мобильного интернета\n'
    '\n'
    '• LTE сейчас на т/о\n'
    '\n'
    '📱 **Рекомендуемые VPN-клиенты:** Happ, Streisand, Shadowrocket, Eclave, v2rayNG, INCY, Throne.\n'
    '\n'
    '💳 **Вопросы по оплате:** отправьте в поддержку ID платежа из /mypayments и описание проблемы.\n'
    'Если кнопки меню устарели, отправьте /start.\n'
    '{5}'
)

GET_DNS_TUNNEL_TEXT = (
    '📋 **Список резолверов:**\n'
    '```\n'
    '{0}\n'
    '```\n'
    '\n'
)

GET_DNS_TUNNEL_TEXT_2 = (
    '📋 **Список резолверов:** файл пуст.\n'
    '\n'
)

GET_DNS_TUNNEL_TEXT_3 = (
    '📋 Список резолверов временно недоступен.\n'
    '\n'
)

GET_DNS_TUNNEL_TEXT_4 = (
    '📋 Список резолверов временно недоступен.\n'
    '\n'
)

GET_DNS_TUNNEL_TEXT_5 = (
    '🌐 **DNS-туннель (free)**\n'
    '\n'
    '• **Сервер:** `{0}`\n'
    '• **Пароль:** `{1}`\n'
    '\n'
    '{2}📱 **Клиенты:**\n'
    '• [MasterDnsVPN](https://github.com/masterking32/MasterDnsVPN/blob/main/README_RU.MD)\n'
    '• Клиенты под Android: [MasterDnsVPN-AndroidClient](https://github.com/Hidden-Node/MasterDnsVPN-AndroidClient)\n'
    '• Для яблодрочеров [NexaTunel App](https://apps.apple.com/app/id6766783641)\n'
    '\n'
    'DNS-туннель -- заяц-тормоз, но чатиться позволит даже в условиях жесткого ограничения мобильного интернета.\n'
    '\n'
    '{3}'
)

PAYMENT_KEYBOARD_INLINEKEYBOARDBUTTON = 'Подробнее'

SEND_PAYMENT_DETAIL_ANSWER = 'Платёж не найден.'

SEND_PROMO_ACCESS = (
    'ℹ️ **Промо-доступ обновлён:**\n'
    '\n'
)

SEND_PROMO_ACCESS_2 = (
    '✅ **Ваш промо-доступ успешно создан!**\n'
    '\n'
)

SEND_PROMO_ACCESS_ANSWER_PHOTO = (
    '♾ **Трафик:** Безлимит\n'
    '📱 **Устройства:** До {0} IP одновременно\n'
    '\n'
    '🔗 **Ваша ссылка на подписку:**\n'
    '`{1}`\n'
    '\n'
    'Рекомендуемые клиенты: Happ, Streisand, Shadowrocket, Eclave, v2rayNG, INCY, Throne.\n'
    'NO TORRENT! NO SPAM! Иначе - БАН!\n'
    '{2}'
)

SEND_PREMIUM_GET_OR_SYNC_ANSWER = 'Предыдущий платёж требует проверки. /paysupport'

SEND_PREMIUM_GET_OR_SYNC_ANSWER_2 = 'Пробный премиум уже использован. Вы можете оформить платную подписку.'

SEND_PREMIUM_GET_OR_SYNC_ANSWER_3 = (
    '🔄 **Премиум-профиль уже существует — подписка актуализирована!**\n'
    'Чтобы продлить на **+{0} дней**, откройте раздел тарифов и выберите продление.\n'
    '\n'
    '⏳ **Действует до:** `{1}`\n'
    '🔗 **Ссылка:** `{2}`\n'
    '\n'
    '{3}'
)

SEND_PREMIUM_GET_OR_SYNC_ANSWER_PHOTO = (
    '💎 **Ваш бесплатный премиум-доступ на {0} дня создан!**\n'
    '\n'
    '📦 **Лимит трафика:** 1 ТБ\n'
    '⏳ **Действует до:** `{1}`\n'
    '📱 **Устройства:** До {2} IP одновременно\n'
    '\n'
    '🔗 **Ваша премиум-ссылка на подписку:**\n'
    '`{3}`\n'
    '\n'
    '{4}'
)

SEND_RENEW_RESULT_ANSWER_PHOTO = (
    '✅ Премиум активирован / продлён на {0} дней!\n'
    'Общий лимит: {1}\n'
    'До: {2}\n'
    'Ссылка: `{3}`\n'
    '{4}'
)

TRIGGER_PREMIUM_RENEW_ACTION_ANSWER = 'Оформление доступа ограничено. Используйте контакты поддержки.'

TRIGGER_PREMIUM_RENEW_ACTION_ANSWER_2 = 'Предыдущий платёж требует проверки. /paysupport'

TRIGGER_PREMIUM_RENEW_ACTION_LABELEDPRICE = '30 дней'

ON_SUCCESSFUL_PAYMENT_ANSWER = 'Не удалось идентифицировать платёж. Обратитесь в /paysupport.'

ON_SUCCESSFUL_PAYMENT_ANSWER_2 = 'Платёж уже учтён.'

ON_SUCCESSFUL_PAYMENT_ANSWER_3 = 'Платёж уже зарегистрирован. Статус: '

ON_SUCCESSFUL_PAYMENT_ANSWER_4 = (
    '\n'
    'ID платежа: {0}\n'
    '/mypayments — история платежей'
)

ON_SUCCESSFUL_PAYMENT_ANSWER_5 = 'Платёж требует проверки. /paysupport. ID: {0}'

ON_SUCCESSFUL_PAYMENT_ANSWER_6 = 'Оплата получена и требует ручной проверки. /paysupport. ID: {0}'

ON_SUCCESSFUL_PAYMENT_ANSWER_7 = 'Оплата получена, но активация требует проверки. /paysupport. ID: {0}'

ON_SUCCESSFUL_PAYMENT_ANSWER_8 = (
    'Оплата подтверждена: {0} Stars.\n'
    'ID платежа: {1}\n'
    'История: /mypayments\n'
    'Для запроса возврата: /paysupport'
)

SEND_MANUAL_PDF_ANSWER = '❌ Файл руководства не найден на сервере.'

SEND_MANUAL_PDF_ANSWER_DOCUMENT = (
    '📘 **Руководство пользования сетью**\n'
    '\n'
    '{0}'
)

CMD_START_ANSWER = (
    'Привет, {0}!\n'
    '\n'
    '{1}Выберите нужный раздел в меню:'
)

CMD_START_ANSWER_2 = 'Быстрые действия:'


REPLY_PROMO_ANSWER = 'Обновляем промо-доступ...'


REPLY_PREMIUM_GET_ANSWER = 'Проверяем / создаём премиум-доступ на {0} дня...'


CB_MY_SUB_ANSWER = 'Загружаем данные подписки...'


CB_PROMO_ANSWER = 'Обновляем промо...'


CB_PREMIUM_GET_ANSWER = 'Проверяем премиум...'


CB_PREMIUM_RENEW_ANSWER = 'Обрабатываем продление...'


CB_MANUAL_ANSWER = 'Отправляем руководство...'


SUPPORT_KEYBOARD_INLINEKEYBOARDBUTTON = '✖ Завершить обращение'

SUPPORT_OPEN_ANSWER = 'Отправка сообщений в поддержку ограничена. Используйте контакты.'

SUPPORT_OPEN_ANSWER_2 = 'Для связи используйте контакты в разделе поддержки.'

SUPPORT_OPEN_ANSWER_3 = 'Поддержка сейчас загружена. Попробуйте чуть позже.'

SUPPORT_OPEN_ANSWER_4 = (
    '✉️ Опишите проблему и приложите скриншоты, если нужно. Каждое сообщение отправляется администратору. Не присылайте пароли, QR-коды и ссылки подписок.\n'
    '\n'
    'Для выхода нажмите кнопку ниже или /cancel. Режим действует 30 минут.'
)

SUPPORT_MYID_ANSWER = 'Ваш Telegram ID: {0}'

SUPPORT_CLOSE_CALLBACK_ANSWER = 'Режим отправки сообщений завершён. Ответ администратора всё равно придёт сюда.'

SUPPORT_CANCEL_ANSWER = 'Режим отправки сообщений завершён.'

MODERATION_KEYBOARD_INLINEKEYBOARDBUTTON = 'Снять '

BOT_BAN_NOTICE = 'Доступ к боту ограничен.'

BOT_BAN_CONTACT = 'Доступ к боту ограничен. '

VPN_BAN_NOTICE = 'Оформление доступа ограничено.'


MODERATION_COMMAND_ANSWER = 'Список пуст.'

MODERATION_COMMAND_ANSWER_2 = 'Использование: /{0} Telegram_ID'

MODERATION_COMMAND_ANSWER_3 = 'Не удалось выполнить операцию. Проверьте журнал и панель.'

MODERATION_CALLBACK_ANSWER = 'Не удалось выполнить операцию. Проверьте панель.'

USER_PAGE_KEYBOARD_INLINEKEYBOARDBUTTON = 'Админка'

ADMIN_OVERVIEW_ANSWER = 'Панель недоступна; сохранённая история.'

ADMIN_OVERVIEW_ANSWER_2 = 'Общая история: {0} событий | {1}/{2} | {3}'

ADMIN_OVERVIEW_ANSWER_3 = (
    '📊 VPN-статистика\n'
    'Уникальных пользователей: {0}\n'
    'Промо: {1}\n'
    'Премиум: {2}\n'
    'Оба профиля: {3}\n'
    'Премиум с истёкшим сроком во всех инбаундах: {4}\n'
    'Премиум с хотя бы одним неистёкшим/бессрочным профилем: {5}\n'
    'VPN-баны среди текущих пользователей: {6}\n'
    'Известные @ники: {7}\n'
    'Инбаунды панели: {8}\n'
    'Платежи: {9}\n'
    'Завершены: {10}\n'
    'Возвращены: {11}\n'
    'Ожидают проверки: {12}\n'
    'Срок не гарантирует доступ: лимит или enable могут ограничивать подключение.'
)

ADMIN_OVERVIEW_INLINEKEYBOARDBUTTON = '👥 Пользователи'

ADMIN_OVERVIEW_INLINEKEYBOARDBUTTON_2 = '📜 Все изменения'

ADMIN_OVERVIEW_ANSWER_4 = (
    '👥 VPN-пользователи: {0} | {1}/{2} | {3}\n'
    'Ники из локального журнала; расход по инбаундам без суммирования.'
)

ADMIN_OVERVIEW_ANSWER_5 = 'Действия: {0}'

ADMIN_OVERVIEW_INLINEKEYBOARDBUTTON_3 = 'Профиль'

ADMIN_OVERVIEW_INLINEKEYBOARDBUTTON_4 = 'История'

ADMIN_RUN_ANSWER = (
    'Панель администратора\n'
    '\n'
)

ADMIN_RUN_ANSWER_2 = 'Панель недоступна; показана сохранённая история.'

ADMIN_RUN_ANSWER_3 = 'История {0}: {1} событий; последние 15. Изменения панели — время обнаружения.'

ADMIN_RUN_ANSWER_4 = 'Нет записей.'

ADMIN_RUN_ANSWER_5 = 'Нет записи с ID пользователя.'

ADMIN_RUN_ANSWER_6 = 'Возврат уже выполнен или требует ручной сверки.'

ADMIN_RUN_ANSWER_7 = 'Не Stars.'

ADMIN_RUN_ANSWER_8 = 'Stars возвращены. VPN-доступ не изменён.'

ADMIN_RUN_ANSWER_9 = 'Статус не допускает сверку.'

ADMIN_RUN_ANSWER_10 = 'Нет сохранённого плана. Нужна ручная проверка.'

ADMIN_RUN_ANSWER_11 = 'Начисление подтверждено. Повторного продления нет.'

ADMIN_RUN_ANSWER_12 = 'План не совпадает с панелью. Автоматически ничего не начислено.'

ADMIN_RUN_ANSWER_13 = 'Допустимо 0–3650 дней, 0–100000 GiB; хотя бы одно значение больше нуля.'

ADMIN_RUN_ANSWER_14 = 'VPN заблокирован или есть незавершённый платёж.'

ADMIN_RUN_ANSWER_15 = 'Для нового клиента укажите и дни, и трафик.'

ADMIN_RUN_ANSWER_16 = 'Начислено: {0}, до {1}, лимит {2}.'

ADMIN_COMMAND_ANSWER = 'Операция не подтверждена. Проверьте журнал и панель перед повтором.'

ADMIN_OVERVIEW_CALLBACK_ANSWER = 'Не удалось получить данные.'

ADMIN_CALLBACK_ANSWER = 'Список пуст.'

ADMIN_CALLBACK_ANSWER_2 = 'Не удалось выполнить запрос.'

SUPPORT_ADMIN_REPLY_ANSWER = 'Ответьте на заголовок обращения SUPPORT, расположенный перед сообщением пользователя.'

SUPPORT_ADMIN_REPLY_ANSWER_2 = 'Можно отправить текст или изображение.'

SUPPORT_ADMIN_REPLY_ANSWER_3 = 'Ответ не доставлен. Возможно, пользователь заблокировал бота.'

SUPPORT_ADMIN_REPLY_ANSWER_4 = '✓ Ответ доставлен.'

SUPPORT_RECEIVE_ANSWER = 'Пришлите текст, фото или изображение файлом до 20 МБ.'

SUPPORT_RECEIVE_ANSWER_2 = 'Сообщение пока не отправлено. Подождите немного и повторите отправку.'

SUPPORT_RECEIVE_ANSWER_3 = 'Не удалось доставить сообщение. Попробуйте позже или используйте контакты поддержки.'

SUPPORT_RECEIVE_ANSWER_4 = '✓ Сообщение передано администратору.'

ON_STARTUP_BOTCOMMAND = 'Панель администратора'

ON_STARTUP_BOTCOMMAND_2 = 'Главное меню'

UNKNOWN_TEXT_ANSWER = 'Не удалось распознать действие. Если меню устарело, отправьте /start.'

ADMIN_BUTTON_PAYMENTS = '💳 Платежи'

ADMIN_BUTTON_PENDING = '⏳ Ожидают'

ADMIN_BUTTON_PAYMENT = '🧾 Платёж'

ADMIN_BUTTON_HISTORY = '📜 История'

ADMIN_BUTTON_USERINFO = '👤 Клиент'

ADMIN_BUTTON_GRANT = '➕ Начислить'

ADMIN_BUTTON_RECONCILE = '🔍 Сверка'

ADMIN_BUTTON_REFUND = '↩ Возврат'

ADMIN_BUTTON_STATS = '📊 Статистика'

ADMIN_BUTTON_BANLIST = '🚫 Блокировки'

ADMIN_BUTTON_USERS = '👥 Пользователи'

ADMIN_BUTTON_CHANGES = '📜 Все изменения'

ADMIN_BUTTON_HELP = '📖 Все команды'

# Общие ошибки и антифлуд
PANEL_REQUEST_ERROR = 'Не удалось получить или обновить данные VPN. Попробуйте позже.'
PAYMENT_ACTION_ERROR = 'Не удалось завершить операцию. Если оплатили, проверьте /mypayments перед повторной попыткой.'
MANUAL_ERROR = 'Не удалось отправить руководство.'
FLOOD_BUSY = '⏳ Секундочку…'
FLOOD_WAIT = '⏳ Обрабатываем запрос…'

# Рассылка
ADMIN_BUTTON_BROADCAST = '📢 Рассылка'
BROADCAST_HELP = 'Использование: /broadcast текст сообщения. Затем проверьте предпросмотр и подтвердите отправку.'
BROADCAST_BUSY = 'Рассылка уже выполняется.'
BROADCAST_TOO_LONG = 'Сообщение слишком длинное (максимум 4096 символов Telegram).'
BROADCAST_PREVIEW = 'Предпросмотр выше. Получателей: {0}. Подтверждение действует 10 минут.'
BROADCAST_CONFIRM = 'Отправить всем'
BROADCAST_CANCEL = 'Отмена'
BROADCAST_EXPIRED = 'Черновик устарел или уже обработан.'
BROADCAST_CANCELLED = 'Рассылка отменена.'
BROADCAST_STARTED = 'Рассылка началась. Получателей: {0}.'
BROADCAST_RESULT = 'Рассылка завершена.\nДоставлено: {0}\nБот заблокирован / доступ запрещён: {1}\nОшибки: {2}'

BROADCAST_SYNC_ERROR = "Не удалось сверить клиентов панели. Рассылка не запущена."
BROADCAST_UNDELIVERED = "{0}: {1}"
