"""LinkedIn scraper for GPT Researcher.

Scrapes public LinkedIn pages (company profiles, posts, etc.) using
BeautifulSoup as the underlying parser. LinkedIn heavily restricts
unauthenticated access, so this scraper acts as a best-effort fallback
that returns whatever content the session can fetch.
"""

from bs4 import BeautifulSoup

from ..utils import get_relevant_images, extract_title, get_text_from_soup, clean_soup


class LinkedInScraper:

    def __init__(self, link, session=None):
        self.link = link
        self.session = session

    def scrape(self):
        """Scrape content from a LinkedIn URL.

        Returns:
            tuple: (content: str, image_urls: list, title: str)
        """
        try:
            response = self.session.get(self.link, timeout=10)
            soup = BeautifulSoup(
                response.content, "lxml", from_encoding=response.encoding
            )

            soup = clean_soup(soup)
            content = get_text_from_soup(soup)
            image_urls = get_relevant_images(soup, self.link)
            title = extract_title(soup)

            return content, image_urls, title

        except Exception as e:
            print(f"LinkedInScraper error for {self.link}: {e}")
            return "", [], ""
