import tempfile
from pathlib import Path

import logging

from PyPDF2 import PdfReader
from fastapi import UploadFile

logger = logging.getLogger(__name__)


async def save_upload_file_to_temp(upload_file: UploadFile) -> Path:
    """
    Асинхронно сохраняет загруженный файл во временный файл.
    Возвращает Path к созданному временному файлу.
    """
    try:
        suffix = Path(upload_file.filename).suffix if upload_file.filename else ".pdf"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await upload_file.read()
            tmp.write(content)
            tmp_path = Path(tmp.name)
            logger.info(f"Файл сохранен во временное расположение: {tmp_path}")
            return tmp_path
    except Exception as e:
        logger.error(f"Ошибка сохранения загруженного файла: {str(e)}", exc_info=True)
        raise Exception(f"Ошибка сохранения файла: {str(e)}")


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Извлекает текст из PDF файла.

    Args:
        pdf_path: Путь к PDF файлу

    Returns:
        Извлеченный текст

    Raises:
        ValueError: Если произошла ошибка при извлечении текста
    """
    try:
        logger.info(f"Начало извлечения текста из PDF: {pdf_path}")
        with open(pdf_path, 'rb') as file:
            reader = PdfReader(file)
            text = ""
            for page_num, page in enumerate(reader.pages, 1):
                extracted_text = page.extract_text() or ""
                text += extracted_text
                logger.debug(f"Страница {page_num}: извлечено {len(extracted_text)} символов")

            logger.info(f"Извлечено всего {len(text)} символов из {len(reader.pages)} страниц")
            return text
    except Exception as e:
        logger.error(f"Ошибка извлечения текста из PDF {pdf_path}: {str(e)}", exc_info=True)
        raise ValueError(f"Ошибка извлечения текста из PDF: {str(e)}")