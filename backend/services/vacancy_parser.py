import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
import logging
from typing import Optional
import re

logger = logging.getLogger(__name__)


class VacancyParser:
    """Parser vacancy"""

    @staticmethod
    def parse_url(url: str) -> Optional[str]:
        """
        Parse vacancy from url
        """
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("Invalid URL format")

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            }

            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            for element in soup(['script', 'style', 'nav', 'footer', 'header']):
                element.decompose()

            text = soup.get_text()

            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            cleaned_text = '\n'.join(chunk for chunk in chunks if chunk)

            logger.info(f"Successfully parsed URL: {url}, chars: {len(cleaned_text)}")
            return cleaned_text

        except requests.exceptions.RequestException as e:
            logger.error(f"Network error parsing URL {url}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Error parsing URL {url}: {str(e)}")
            return None

    @staticmethod
    def extract_vacancy_metadata(text: str) -> dict:
        """
        Extract metadata from text
        """
        metadata = {
            "word_count": len(text.split()),
            "char_count": len(text),
            "has_salary": bool(re.search(r'\d+[\s\-\–\—]+\d*\s*(тыс|руб|USD|EUR|K|₽)', text, re.IGNORECASE)),
            "has_contacts": bool(re.search(r'@|\+7|тел|phone|contact|email', text, re.IGNORECASE)),
        }
        return metadata