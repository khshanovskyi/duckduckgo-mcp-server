import logging
import os
import sys
import traceback
import urllib.parse

import httpx
from bs4 import BeautifulSoup

from src._base_tool import BaseTool
from src._models import SearchResult

logging.basicConfig(level=os.getenv('LOG_LEVEL', logging.INFO))
logger = logging.getLogger(__name__)


class DuckDuckGoSearcher(BaseTool):
    """DuckDuckGo search client with rate limiting"""

    BASE_URL = "https://html.duckduckgo.com/html"

    def __init__(self, requests_per_minute: int = 30):
        super().__init__(requests_per_minute)

    def format_results_to_str(self, results: list[SearchResult]) -> str:
        """Format results in a natural language style for LLM processing"""
        if not results:
            return "No results found. This could be due to bot detection or no matches. Try rephrasing your query or waiting a few minutes."

        output = [f"Found {len(results)} search results:\n"]

        for result in results:
            output.extend([
                f"{result.position}. {result.title}",
                f"   URL: {result.link}",
                f"   Summary: {result.snippet}",
                ""
            ])

        return "\n".join(output)

    def _extract_url(self, raw_url: str) -> str:
        """Extract actual URL from DuckDuckGo redirect"""
        if not raw_url:
            return ""

        if "y.js" in raw_url or "y.js?" in raw_url:
            return ""

        if "//duckduckgo.com/l/?uddg=" in raw_url:
            try:
                decoded = urllib.parse.unquote(raw_url.split("uddg=")[1].split("&")[0])
                return decoded
            except (IndexError, ValueError):
                return ""

        return raw_url

    async def search(self, query: str, max_results: int = 10) -> list[SearchResult]:
        """
        Perform DuckDuckGo search and return results

        Args:
            query: Search query string
            max_results: Maximum number of results to return

        Returns:
            List of SearchResult objects
        """
        try:
            await self.rate_limiter.acquire()

            data = {"q": query, "b": "", "kl": ""}
            logger.info(f"Searching DuckDuckGo for: {query}")

            async with self.get_client() as client:
                response = await client.post(
                    self.BASE_URL,
                    data=data,
                    headers=self.HEADERS,
                )
                response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")
            results = []

            for result_elem in soup.select(".result"):
                title_elem = result_elem.select_one(".result__title")
                if not title_elem:
                    continue

                link_elem = title_elem.find("a")
                if not link_elem:
                    continue

                title = link_elem.get_text(strip=True)
                raw_link = link_elem.get("href", "")
                link = self._extract_url(raw_link)

                if not link:
                    continue

                snippet_elem = result_elem.select_one(".result__snippet")
                snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""

                results.append(
                    SearchResult(
                        title=title,
                        link=link,
                        snippet=snippet,
                        position=len(results) + 1,
                    )
                )

                if len(results) >= max_results:
                    break

            logger.info(f"Successfully found {len(results)} results")
            return results

        except httpx.TimeoutException:
            logger.error("Search request timed out")
            return []
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error {e.response.status_code}: {str(e)}")
            return []
        except httpx.HTTPError as e:
            logger.error(f"HTTP error occurred: {str(e)}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error during search: {str(e)}")
            traceback.print_exc(file=sys.stderr)
            return []
