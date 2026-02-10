import logging
from pathlib import Path

from core.config import Config

from telegram import Bot, TelegramError

logger = logging.getLogger(__name__)


class TelegramLogHandler(logging.Handler):
    """Кастомный обработчик для отправки логов в Telegram"""

    def __init__(self):
        super().__init__()
        self.token = Config.TELEGRAM_BOT_TOKEN
        self.chat_id = Config.TELEGRAM_CHAT_ID
        self.bot = None

        if self.token and self.chat_id:
            try:
                self.bot = Bot(token=self.token)
                self.bot.get_me()
            except Exception as e:
                print(f"⚠️ Не удалось инициализировать Telegram бота: {e}")
                self.bot = None
        else:
            print("⚠️ Telegram токен или chat_id не настроены. Telegram логирование отключено.")

    def emit(self, record: logging.LogRecord):
        """Отправляет лог сообщение в Telegram"""
        if not self.bot:
            return

        try:
            message = self.format(record)

            if len(message) > 4000:
                message = message[:4000] + "\n... (сообщение обрезано)"

            message = self._escape_markdown(message)
            levelname = self._escape_markdown(record.levelname)
            name = self._escape_markdown(record.name)

            level_emojis = {
                "CRITICAL": "🔥",
                "ERROR": "❌",
                "WARNING": "⚠️",
                "INFO": "ℹ️",
                "DEBUG": "🔍"
            }
            emoji = level_emojis.get(record.levelname, "")
            text = f"{emoji} {levelname}\n{name}\n\n{message}"

            self.bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode='MarkdownV2',
                disable_web_page_preview=True
            )

        except TelegramError as e:
            print(f"⚠️ Не удалось отправить лог в Telegram: {e}")
        except Exception as e:
            print(f"⚠️ Ошибка в TelegramLogHandler: {e}")

    def _escape_markdown(self, text: str) -> str:
        """Экранирует Markdown спецсимволы"""
        if not text:
            return text

        chars_to_escape = ['_', '*', '`', '[', ']', '(', ')', '~', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']

        for char in chars_to_escape:
            text = text.replace(char, f'\\{char}')

        return text


def setup_logging(
    log_level: str = Config.LOG_LEVEL,
    log_to_file: bool = True,
    log_to_telegram: bool = True,
    log_dir: str = Config.LOG_DIR
):
    """
    Настраивает логирование для приложения

    Args:
        log_level: Уровень логирования (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_to_file: Писать ли логи в файл
        log_to_telegram: Отправлять ли логи в Telegram
        log_dir: Директория для логов
    """

    if log_to_file:
        Path(log_dir).mkdir(exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))

    root_logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. Обработчик для консоли (всегда включен)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # 2. Обработчик для файла (с ротацией)
    if log_to_file:
        file_handler = logging.handlers.RotatingFileHandler(
            filename=f"{log_dir}/app.log",
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.INFO)
        root_logger.addHandler(file_handler)

    # 3. Обработчик для Telegram (только ERROR и выше)
    if log_to_telegram and Config.TELEGRAM_BOT_TOKEN and Config.TELEGRAM_CHAT_ID:
        telegram_handler = TelegramLogHandler()
        telegram_handler.setFormatter(formatter)
        telegram_handler.setLevel(
            getattr(logging, Config.TELEGRAM_LOG_LEVEL.upper())
        )
        root_logger.addHandler(telegram_handler)

        temp_logger = logging.getLogger(__name__)
        temp_logger.propagate = False
        temp_logger.handlers = [h for h in root_logger.handlers if not isinstance(h, TelegramLogHandler)]
        if not temp_logger.handlers:
            temp_logger.addHandler(logging.StreamHandler())
        temp_logger.info("🚀 Telegram логирование инициализировано")

    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("fastapi").setLevel(logging.INFO)

    logger = logging.getLogger(__name__)
    logger.info(f"✅ Логирование настроено. Уровень: {log_level}")
