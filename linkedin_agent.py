from __future__ import annotations

import dataclasses
import datetime as dt
import json
import re
from typing import Iterable, List, Optional
from urllib.parse import quote_plus, urljoin

import bs4
import requests


USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


@dataclasses.dataclass
class JobPosting:
    job_id: str
    title: str
    company: str
    location: str
    listed_at: str
    listed_minutes_ago: int
    job_url: str
    apply_url: Optional[str]
    is_easy_apply: bool
    founder_name: Optional[str]
    founder_linkedin_url: Optional[str]


class LinkedInJobAgent:
    """Fetch startup-focused jobs from LinkedIn public guest endpoints."""

    BASE_URL = "https://www.linkedin.com"

    def __init__(self, timeout: int = 20):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"})
        self.timeout = timeout

    def run(self, keywords: Iterable[str], locations: Iterable[str], limit: int = 100) -> List[JobPosting]:
        cards = self._fetch_search_cards(keywords=keywords, locations=locations)
        jobs: List[JobPosting] = []
        for card in cards:
            job = self._card_to_job(card)
            if not job:
                continue

            if job.listed_minutes_ago > 24 * 60:
                continue

            apply_url, is_easy_apply = self._fetch_apply_link(job.job_id)
            founder_name, founder_url = self._find_founder_linkedin(job.company)

            job.apply_url = apply_url
            job.is_easy_apply = is_easy_apply
            job.founder_name = founder_name
            job.founder_linkedin_url = founder_url
            jobs.append(job)

            if len(jobs) >= limit:
                break

        jobs.sort(key=lambda x: x.listed_minutes_ago)
        return jobs

    def _fetch_search_cards(self, keywords: Iterable[str], locations: Iterable[str]) -> List[bs4.Tag]:
        cards: List[bs4.Tag] = []
        seen_ids = set()

        for keyword in keywords:
            for location in locations:
                params = {
                    "keywords": keyword,
                    "location": location,
                    "f_TPR": "r86400",  # last 24h
                    "sortBy": "DD",  # date desc
                    "start": "0",
                }
                response = self.session.get(
                    f"{self.BASE_URL}/jobs-guest/jobs/api/seeMoreJobPostings/search",
                    params=params,
                    timeout=self.timeout,
                )
                response.raise_for_status()

                soup = bs4.BeautifulSoup(response.text, "html.parser")
                for li in soup.select("li"):
                    job_id = li.get("data-entity-urn", "")
                    if not job_id:
                        a = li.select_one("a.base-card__full-link")
                        href = a.get("href") if a else ""
                        found = re.search(r"currentJobId=(\d+)", href or "")
                        if found:
                            job_id = found.group(1)
                    if not job_id:
                        continue

                    job_id = re.sub(r"\D", "", job_id)
                    if not job_id or job_id in seen_ids:
                        continue
                    seen_ids.add(job_id)
                    cards.append(li)
        return cards

    def _card_to_job(self, card: bs4.Tag) -> Optional[JobPosting]:
        title_el = card.select_one("h3.base-search-card__title")
        company_el = card.select_one("h4.base-search-card__subtitle")
        location_el = card.select_one("span.job-search-card__location")
        time_el = card.select_one("time")
        link_el = card.select_one("a.base-card__full-link")

        href = link_el.get("href") if link_el else ""
        found = re.search(r"currentJobId=(\d+)", href or "")
        job_id = found.group(1) if found else None
        if not job_id:
            return None

        listed_at = time_el.get_text(" ", strip=True) if time_el else ""
        listed_minutes = self._parse_relative_minutes(listed_at)

        job_url = href if href.startswith("http") else urljoin(self.BASE_URL, href)
        return JobPosting(
            job_id=job_id,
            title=(title_el.get_text(" ", strip=True) if title_el else "Unknown"),
            company=(company_el.get_text(" ", strip=True) if company_el else "Unknown"),
            location=(location_el.get_text(" ", strip=True) if location_el else "Unknown"),
            listed_at=listed_at,
            listed_minutes_ago=listed_minutes,
            job_url=job_url,
            apply_url=None,
            is_easy_apply=False,
            founder_name=None,
            founder_linkedin_url=None,
        )

    def _fetch_apply_link(self, job_id: str) -> tuple[Optional[str], bool]:
        details_url = f"{self.BASE_URL}/jobs-guest/jobs/api/jobPosting/{job_id}"
        try:
            response = self.session.get(details_url, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException:
            return None, False

        soup = bs4.BeautifulSoup(response.text, "html.parser")
        apply_btn = soup.select_one("a.top-card-layout__button")
        if not apply_btn:
            return None, False

        apply_url = apply_btn.get("href")
        apply_text = apply_btn.get_text(" ", strip=True).lower()
        is_easy_apply = "easy apply" in apply_text
        return apply_url, is_easy_apply

    def _find_founder_linkedin(self, company: str) -> tuple[Optional[str], Optional[str]]:
        query = quote_plus(f"{company} founder site:linkedin.com/in")
        url = f"https://duckduckgo.com/html/?q={query}"
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException:
            return None, None

        soup = bs4.BeautifulSoup(response.text, "html.parser")
        for result in soup.select("div.result"):
            anchor = result.select_one("a.result__a")
            if not anchor:
                continue
            href = anchor.get("href", "")
            title = anchor.get_text(" ", strip=True)
            if "linkedin.com/in/" in href:
                return title, href
        return None, None

    @staticmethod
    def _parse_relative_minutes(text: str) -> int:
        text = (text or "").strip().lower()
        if not text:
            return 999999
        num_match = re.search(r"(\d+)", text)
        n = int(num_match.group(1)) if num_match else 0
        if "min" in text:
            return n
        if "hour" in text or "hr" in text:
            return n * 60
        if "day" in text:
            return n * 24 * 60
        if "week" in text:
            return n * 7 * 24 * 60
        if "month" in text:
            return n * 30 * 24 * 60
        return 999999


def jobs_to_json(jobs: List[JobPosting]) -> str:
    return json.dumps([dataclasses.asdict(job) for job in jobs], indent=2)
