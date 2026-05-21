"""Browser manager skill for GPT Researcher.

This module provides the BrowserManager class that handles web scraping
and content extraction from URLs.
"""

import logging
import os
import re
from urllib.parse import urlparse

from gpt_researcher.utils.workers import WorkerPool

from ..actions.utils import stream_output
from ..actions.web_scraping import scrape_urls
from ..scraper.utils import get_image_hash

logger = logging.getLogger(__name__)


def _sanitize_filename(name: str, max_length: int = 120) -> str:
    """Turn an arbitrary string into a safe filesystem name."""
    name = re.sub(r'https?://', '', name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name)
    name = re.sub(r'_+', '_', name).strip('_. ')
    return name[:max_length] if name else 'untitled'


class BrowserManager:
    """Manages web browsing and content scraping for research.

    This class handles URL scraping, content extraction, and image
    selection during the research process.

    Attributes:
        researcher: The parent GPTResearcher instance.
        worker_pool: Pool of workers for parallel scraping.
    """

    def __init__(self, researcher):
        """Initialize the BrowserManager.

        Args:
            researcher: The GPTResearcher instance that owns this manager.
        """
        self.researcher = researcher
        self.worker_pool = WorkerPool(
            researcher.cfg.max_scraper_workers,
            researcher.cfg.scraper_rate_limit_delay
        )

    async def browse_urls(self, urls: list[str]) -> list[dict]:
        """
        Scrape content from a list of URLs.

        Args:
            urls (list[str]): list of URLs to scrape.

        Returns:
            list[dict]: list of scraped content results.
        """
        if self.researcher.verbose:
            await stream_output(
                "logs",
                "scraping_urls",
                f"🌐 Scraping content from {len(urls)} URLs...",
                self.researcher.websocket,
            )

        scraped_content, images = await scrape_urls(
            urls, self.researcher.cfg, self.worker_pool
        )
        self.researcher.add_research_sources(scraped_content)
        new_images = self.select_top_images(images, k=4)  # Select top 4 images
        self.researcher.add_research_images(new_images)

        self._save_scraped_chunks(scraped_content)

        if self.researcher.verbose:
            await stream_output(
                "logs",
                "scraping_content",
                f"📄 Scraped {len(scraped_content)} pages of content",
                self.researcher.websocket,
            )
            await stream_output(
                "logs",
                "scraping_images",
                f"🖼️ Selected {len(new_images)} new images from {len(images)} total images",
                self.researcher.websocket,
                True,
                new_images,
            )
            await stream_output(
                "logs",
                "scraping_complete",
                f"🌐 Scraping complete",
                self.researcher.websocket,
            )

        return scraped_content

    def _save_scraped_chunks(self, scraped_content: list[dict]) -> None:
        """Persist every scraped page to disk for source verification.

        Saves each piece of scraped content to:
            outputs/<query_folder>/<source_url_filename>.txt

        Each file contains a header with the source URL and title,
        followed by the full raw content.
        """
        if not scraped_content:
            return

        query = getattr(self.researcher, 'query', '') or 'unknown_query'
        folder_name = _sanitize_filename(query)
        output_dir = os.path.join('outputs', folder_name)

        try:
            os.makedirs(output_dir, exist_ok=True)
        except OSError as e:
            logger.warning("Could not create output directory %s: %s", output_dir, e)
            return

        for item in scraped_content:
            url = item.get('url', '')
            raw_content = item.get('raw_content')
            title = item.get('title', '')

            if not raw_content:
                continue

            parsed = urlparse(url)
            domain = parsed.netloc or 'unknown_domain'
            path_part = parsed.path.strip('/')
            url_label = f"{domain}__{path_part}" if path_part else domain
            file_name = _sanitize_filename(url_label) + '.txt'
            file_path = os.path.join(output_dir, file_name)

            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(f"SOURCE URL: {url}\n")
                    f.write(f"TITLE: {title}\n")
                    f.write(f"{'=' * 80}\n\n")
                    f.write(raw_content)
                logger.info("Saved scraped content: %s", file_path)
            except OSError as e:
                logger.warning("Failed to save scraped content for %s: %s", url, e)

    def select_top_images(self, images: list[dict], k: int = 2) -> list[str]:
        """
        Select most relevant images and remove duplicates based on image content.

        Args:
            images (list[dict]): list of image dictionaries with 'url' and 'score' keys.
            k (int): Number of top images to select if no high-score images are found.

        Returns:
            list[str]: list of selected image URLs.
        """
        unique_images = []
        seen_hashes = set()
        current_research_images = self.researcher.get_research_images()

        # Process images in descending order of their scores
        for img in sorted(images, key=lambda im: im["score"], reverse=True):
            img_hash = get_image_hash(img['url'])
            if (
                img_hash
                and img_hash not in seen_hashes
                and img['url'] not in current_research_images
            ):
                seen_hashes.add(img_hash)
                unique_images.append(img["url"])

                if len(unique_images) == k:
                    break

        return unique_images
