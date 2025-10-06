import logging
import os
import re
import sys
import traceback

import httpx
from bs4 import BeautifulSoup

from src._base_tool import BaseTool

logging.basicConfig(level=os.getenv('LOG_LEVEL', logging.INFO))
logger = logging.getLogger(__name__)


class WebContentFetcher(BaseTool):
    """Web page content fetcher with rate limiting"""

    MAX_CONTENT_LENGTH = 8000

    def __init__(self, requests_per_minute: int = 20):
        super().__init__(requests_per_minute)

    def _clean_text(self, soup: BeautifulSoup) -> str:
        """Extract and clean text from parsed HTML"""
        # Remove unwanted elements
        for element in soup(["script", "style", "nav", "header", "footer", "aside", "iframe"]):
            element.decompose()

        text = soup.get_text()

        # Clean up whitespace
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = " ".join(chunk for chunk in chunks if chunk)
        text = re.sub(r"\s+", " ", text).strip()

        # Truncate if too long
        if len(text) > self.MAX_CONTENT_LENGTH:
            text = text[:self.MAX_CONTENT_LENGTH] + "... [content truncated]"

        return text

    async def fetch_and_parse(self, url: str) -> str:
        """
        Fetch and parse content from a webpage

        Args:
            url: The webpage URL to fetch

        Returns:
            Cleaned text content from the webpage
        """
        try:
            await self.rate_limiter.acquire()
            logger.info(f"Fetching content from: {url}")

            async with self.get_client() as client:
                response = await client.get(url, headers=self.HEADERS)
                response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")
            text = self._clean_text(soup)

            logger.info(f"Successfully fetched content ({len(text)} characters)")
            return text

        except httpx.TimeoutException:
            error_msg = "Error: The request timed out while trying to fetch the webpage."
            logger.error(f"Request timed out for URL: {url}")
            return error_msg
        except httpx.HTTPStatusError as e:
            error_msg = f"Error: HTTP {e.response.status_code} - Could not access the webpage"
            logger.error(f"HTTP error {e.response.status_code} for {url}")
            return error_msg
        except httpx.HTTPError as e:
            error_msg = f"Error: Could not access the webpage ({type(e).__name__})"
            logger.error(f"HTTP error occurred while fetching {url}: {str(e)}")
            return error_msg
        except Exception as e:
            error_msg = f"Error: An unexpected error occurred while fetching the webpage"
            logger.error(f"Error fetching content from {url}: {str(e)}")
            traceback.print_exc(file=sys.stderr)
            return error_msg
