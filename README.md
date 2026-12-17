# Telegram-бот для краткого пересказа

Бот принимает текст от 3 до 300 символов на сообщение и возвращает краткий пересказ. Сообщения, отправленные с паузой меньше двух секунд, получают один общий ответ. Доступ ограничен Telegram ID проверяющего.

## Запуск

Установите Python 3.15 и выполните:

```sh
python3.15 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
cp .env.example .env
```

Заполните `TELEGRAM_BOT_TOKEN` токеном от BotFather и `TELEGRAM_ALLOWED_USER_ID` числовым ID аккаунта @dmitbor. Устанавливайте значения в локальном `.env` или в окружении хостинга. Без LLM можно проверить доступ и валидацию.

Для пересказа установите `python -m pip install -e '.[llm]'` и задайте `LLM_ENABLED=true`, `LLM_PROVIDER` и `LLM_MODEL`. Для `openai` нужен `LLM_API_KEY`. Для `openai-compatible` задайте `LLM_BASE_URL` и, если сервер требует ключ, `LLM_API_KEY`.

Запуск: `python -m app`. Логи выводятся в терминал. Для остановки нажмите Ctrl+C. Для перезапуска повторите команду. Одновременно запускайте только один экземпляр с одним токеном.

- [ТЗ](docs/requirements.md)
- [RoadMap](docs/roadmap.md)
- [Архитектура](docs/architecture.md)
- [Инструкция пользователя](docs/user.md)
- [Инструкция ИТ-поддержки](docs/support.md)
- [Инструкция разработчика](docs/developer.md)
- [Промпты](docs/prompts.pdf)

При разработке использовался Codex.
