#!/usr/bin/env python3
"""
AI Competitor Tracker - Main Scraping Logic
Monitors AI companies and generates competitive intelligence reports.
"""

import requests
from bs4 import BeautifulSoup
import json
import os
import time
import random
from datetime import datetime
from typing import List, Dict, Any


class CompetitorScraper:
    def __init__(self, config_file: str = "config.json"):
        """Initialize the scraper with configuration."""
        self.config = self.load_config(config_file)
        self.session = requests.Session()
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:89.0) Gecko/20100101 Firefox/89.0'
        ]
        self.setup_session()

    def setup_session(self):
        """Setup session with realistic headers to avoid bot detection."""
        headers = {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        self.session.headers.update(headers)

    def get_with_retry(self, url: str, max_retries: int = 3) -> requests.Response:
        """Make HTTP request with retry logic and rotating user agents."""
        for attempt in range(max_retries):
            try:
                self.session.headers['User-Agent'] = random.choice(self.user_agents)

                time.sleep(random.uniform(1, 3))

                response = self.session.get(url, timeout=15)

                if response.status_code == 403:
                    print(f"403 error on attempt {attempt + 1}, retrying with different user agent...")
                    if attempt < max_retries - 1:
                        time.sleep(random.uniform(3, 6))
                        continue

                response.raise_for_status()
                return response

            except requests.exceptions.RequestException as e:
                print(f"Attempt {attempt + 1} failed for {url}: {str(e)}")
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(2, 5))
                else:
                    raise

        raise requests.exceptions.RequestException(f"Failed after {max_retries} attempts")

    def load_config(self, config_file: str) -> Dict[str, Any]:
        """Load configuration from JSON file."""
        try:
            with open(config_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Config file {config_file} not found. Using default settings.")
            return {"competitors": []}

    def get_site_specific_selectors(self, company: str, url: str) -> Dict[str, List[str]]:
        """Get website-specific CSS selectors for each competitor."""
        selectors = {
            'OpenAI': {
                'containers': ['article', '.post-preview'],
                'title_selectors': ['h3 a', 'h2 a', '.post-title a'],
                'fallback_containers': ['.blog-post', '.content-item']
            },
            'Google AI': {
                'containers': ['.blog-post-item', 'article', '.blog-post'],
                'title_selectors': ['.blog-post-item h2', '.blog-post-title', 'h2 a', 'h3 a'],
                'fallback_containers': ['[class*="blog-post"]', '.entry', '.item']
            },
            'Microsoft AI': {
                'containers': ['.c-card', 'article', '.blog-post'],
                'title_selectors': ['h3 a', 'h2 a', '.c-heading a'],
                'fallback_containers': ['.post', '.entry']
            },
            'Anthropic': {
                'containers': ['.news-item', 'article', '.post'],
                'title_selectors': ['h2 a', 'h3 a', '.title a'],
                'fallback_containers': ['.content-item', '.entry']
            },
            'DeepMind': {
                'containers': ['.blog-post-item', 'article', '.blog-post'],
                'title_selectors': ['h3.blog-title', '.blog-post-title', '.blog-post-item h3', 'h2 a', 'h3 a'],
                'fallback_containers': ['[class*="blog-post"]', '.content-item', '.entry']
            }
        }

        return selectors.get(company, {
            'containers': ['article', '.post', '.news-item'],
            'title_selectors': ['h2 a', 'h3 a', 'a'],
            'fallback_containers': ['.entry', '.item']
        })

    def extract_articles_with_selectors(self, soup, selectors: Dict[str, List[str]], company: str, base_url: str) -> List[Dict[str, str]]:
        """Extract articles using website-specific selectors."""
        articles = []

        # Try main containers first
        containers_found = []
        for container_selector in selectors.get('containers', []):
            containers = soup.select(container_selector)
            containers_found.extend(containers)

        # If no containers found, try fallback containers
        if not containers_found:
            for container_selector in selectors.get('fallback_containers', []):
                containers = soup.select(container_selector)
                containers_found.extend(containers)

        # If still no containers, try generic approach
        if not containers_found:
            containers_found = soup.find_all(['article', 'div'], class_=['post', 'article', 'news-item', 'blog-post', 'entry'])

        print(f"Found {len(containers_found)} potential containers for {company}")

        for i, container in enumerate(containers_found[:10]):  # Limit to first 10 to avoid spam
            title_elem = None
            link = ''

            # Try website-specific title selectors
            for title_selector in selectors.get('title_selectors', []):
                title_elem = container.select_one(title_selector)
                if title_elem:
                    print(f"  Found title with selector '{title_selector}': {title_elem.get_text().strip()[:50]}...")
                    break

            # Fallback to generic title extraction
            if not title_elem:
                title_elem = container.find(['h1', 'h2', 'h3', 'h4', 'a'])
                if title_elem:
                    print(f"  Found title with generic selector: {title_elem.get_text().strip()[:50]}...")

            if title_elem:
                title = title_elem.get_text().strip()

                # Extract just the main title part (split on newlines and take first substantial part)
                title_lines = [line.strip() for line in title.split('\n') if line.strip()]
                if title_lines:
                    # Use the longest meaningful line as the title
                    title = max(title_lines, key=len)

                if len(title) < 5 or len(title) > 300:  # Increased max length for research titles
                    print(f"  Skipping title (length {len(title)}): {title[:50]}...")
                    continue

                # Extract link
                if title_elem.name == 'a':
                    link = title_elem.get('href', '')
                else:
                    link_elem = container.find('a')
                    if link_elem:
                        link = link_elem.get('href', '')

                print(f"  Found link: {link}")

                # Convert relative links to absolute
                if link and not link.startswith(('http', 'mailto', '#')):
                    link = requests.compat.urljoin(base_url, link)

                # Skip if no meaningful link
                if not link or link == base_url:
                    print(f"  Skipping - no valid link")
                    continue

                articles.append({
                    'company': company,
                    'title': title,
                    'link': link,
                    'scraped_at': datetime.now().isoformat()
                })
                print(f"  ✓ Added article: {title[:50]}...")

        return articles

    def scrape_reddit_json(self, url: str, company: str) -> List[Dict[str, str]]:
        """Scrape Reddit JSON API for posts."""
        try:
            response = self.get_with_retry(url)
            data = response.json()

            articles = []
            posts = data.get('data', {}).get('children', [])

            for post in posts[:10]:  # Limit to top 10 posts
                post_data = post.get('data', {})
                title = post_data.get('title', '').strip()
                permalink = post_data.get('permalink', '')

                if title and permalink:
                    link = f"https://www.reddit.com{permalink}"
                    articles.append({
                        'company': company,
                        'title': title,
                        'link': link,
                        'scraped_at': datetime.now().isoformat()
                    })

            return articles

        except Exception as e:
            print(f"Error scraping Reddit {url}: {str(e)}")
            return []

    def scrape_website(self, url: str, company: str) -> List[Dict[str, str]]:
        """Scrape a single website for news and updates."""
        try:
            # Handle Reddit JSON URLs differently
            if '.json' in url and 'reddit.com' in url:
                return self.scrape_reddit_json(url, company)

            response = self.get_with_retry(url)
            soup = BeautifulSoup(response.content, 'html.parser')

            selectors = self.get_site_specific_selectors(company, url)
            articles = self.extract_articles_with_selectors(soup, selectors, company, url)

            # Remove duplicates based on title
            seen_titles = set()
            unique_articles = []
            for article in articles:
                if article['title'] not in seen_titles:
                    seen_titles.add(article['title'])
                    unique_articles.append(article)

            return unique_articles

        except Exception as e:
            print(f"Error scraping {url}: {str(e)}")
            return []

    def scrape_all_competitors(self) -> List[Dict[str, str]]:
        """Scrape all competitor websites."""
        all_articles = []

        for competitor in self.config.get('competitors', []):
            company = competitor.get('name', 'Unknown')
            url = competitor.get('url', '')

            if url:
                print(f"Scraping {company}...")
                articles = self.scrape_website(url, company)
                all_articles.extend(articles)
                print(f"Found {len(articles)} articles from {company}")

        return all_articles

    def generate_report(self, articles: List[Dict[str, str]]) -> str:
        """Generate a markdown report from scraped articles."""
        report_date = datetime.now().strftime("%Y-%m-%d")

        report = f"# AI Competitor Intelligence Report - {report_date}\n\n"

        # Group articles by company
        companies = {}
        for article in articles:
            company = article['company']
            if company not in companies:
                companies[company] = []
            companies[company].append(article)

        for company, company_articles in companies.items():
            report += f"## {company}\n\n"
            for article in company_articles:
                report += f"- [{article['title']}]({article['link']})\n"
            report += "\n"

        report += f"*Report generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n"

        return report

    def save_report(self, report: str) -> str:
        """Save the report to the reports directory."""
        os.makedirs('reports', exist_ok=True)

        filename = f"reports/competitor_report_{datetime.now().strftime('%Y-%m-%d')}.md"

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(report)

        return filename

    def run(self):
        """Run the complete scraping and reporting process."""
        print("Starting AI Competitor Tracker...")

        articles = self.scrape_all_competitors()

        if articles:
            report = self.generate_report(articles)
            filename = self.save_report(report)
            print(f"Report generated: {filename}")
            print(f"Total articles found: {len(articles)}")
        else:
            print("No articles found.")


if __name__ == "__main__":
    scraper = CompetitorScraper()
    scraper.run()