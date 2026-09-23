import logging
import os
import sys
import traceback
from contextlib import asynccontextmanager

from fastmcp import FastMCP

from src._fetch import WebContentFetcher
from src._search import DuckDuckGoSearcher

logging.basicConfig(
    level=os.getenv('LOG_LEVEL', logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stderr)]
)
logger = logging.getLogger(__name__)

searcher = DuckDuckGoSearcher()
fetcher = WebContentFetcher()


async def cleanup():
    """Cleanup resources on shutdown"""
    logger.info("Cleaning up resources...")
    try:
        await searcher.close()
        await fetcher.close()
        logger.info("Cleanup completed successfully")
    except Exception as e:
        logger.error(f"Error during cleanup: {e}", exc_info=True)


@asynccontextmanager
async def lifespan(server: FastMCP):
    """Close HTTP clients on the server's event loop when it shuts down"""
    try:
        yield
    finally:
        await cleanup()


# Initialize MCP server
mcp = FastMCP("ddg-search", lifespan=lifespan)


@mcp.tool()
async def search(query: str, max_results: int = 10) -> str:
    """
    Search DuckDuckGo and return formatted results.

    Args:
        query: The search query string
        max_results: Maximum number of results to return (default: 10, max: 50)

    Returns:
        Formatted search results as a string
    """
    if not query or not query.strip():
        return "Error: Search query cannot be empty"

    max_results = max(1, min(max_results, 50))  # Clamp between 1-50

    try:
        results = await searcher.search(query.strip(), max_results)
        return searcher.format_results_to_str(results)
    except Exception as e:
        error_msg = f"An error occurred while searching: {str(e)}"
        traceback.print_exc(file=sys.stderr)
        return error_msg


@mcp.tool()
async def fetch_content(url: str) -> str:
    """
    Fetch and parse content from a webpage URL.

    Args:
        url: The webpage URL to fetch content from

    Returns:
        Cleaned text content from the webpage
    """
    if not url or not url.strip():
        return "Error: URL cannot be empty"

    url = url.strip()

    if not url.startswith(("http://", "https://")):
        return "Error: URL must start with http:// or https://"

    return await fetcher.fetch_and_parse(url)


def main():
    """Main entry point for the MCP server"""
    transport = os.getenv("MCP_TRANSPORT", "stdio").lower()

    if transport == "streamable-http":
        logger.info("Starting MCP server with streamable-http transport")
        mcp.run(
            transport="streamable-http",
            host="0.0.0.0",
            port=8000,
            log_level="DEBUG",
            # MCP 2026-07-28 is sessionless; also serve legacy-protocol clients without sessions
            stateless_http=True,
        )
    else:
        logger.info("Starting MCP server with stdio transport")
        mcp.run()


if __name__ == "__main__":
    main()
