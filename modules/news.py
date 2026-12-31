"""
News Module - Получение новостей.
NewsAPI (если задан ключ) или RSS-ленты без API-ключа.
"""

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List

import requests


class NewsModule:
    """Модуль для получения новостей."""

    RSS_SOURCES = {
        "general": ["https://lenta.ru/rss/news", "https://ria.ru/export/rss2/archive/index.xml"],
        "technology": ["https://habr.com/ru/rss/news/?fl=ru", "https://lenta.ru/rss/news"],
        "business": ["https://lenta.ru/rss/news", "https://ria.ru/export/rss2/archive/index.xml"],
        "sports": ["https://lenta.ru/rss/news", "https://ria.ru/export/rss2/archive/index.xml"],
    }

    def __init__(self, brain):
        self.brain = brain
        self.logger = brain.logger
        self.api_key = brain.config.get_env("NEWS_API_KEY")
        self.base_url = "https://newsapi.org/v2"
        self.cache = {}
        self.cache_timeout = 900

    @property
    def api_key(self) -> str:
        try:
            env_val = self.brain.config.get_env("NEWS_API_KEY")
        except Exception:
            env_val = None
        if isinstance(env_val, str):
            return env_val.strip()
        return str(getattr(self, "_api_key", "") or "").strip()

    @api_key.setter
    def api_key(self, value):
        self._api_key = str(value or "").strip()

    def _cache_get(self, key: str):
        import time
        if key in self.cache and time.time() - self.cache[key]["time"] < self.cache_timeout:
            return self.cache[key]["data"]
        return None

    def _cache_put(self, key: str, data: Dict):
        import time
        self.cache[key] = {"data": data, "time": time.time()}

    @staticmethod
    def _clean_text(value: str) -> str:
        text = re.sub(r"<[^>]+>", " ", str(value or ""))
        text = html.unescape(text)
        return re.sub(r"\s+", " ", text).strip()

    def _fetch_rss(self, category: str, page_size: int) -> Dict:
        urls = self.RSS_SOURCES.get(category) or self.RSS_SOURCES["general"]
        last_err = None
        for url in urls:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 JARVIS"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    raw = resp.read()
                root = ET.fromstring(raw)
                items = root.findall(".//item")[:page_size]
                articles = []
                for item in items:
                    title = self._clean_text(item.findtext("title") or "")
                    if not title:
                        continue
                    articles.append({
                        "title": title,
                        "description": self._clean_text(item.findtext("description") or "")[:300],
                        "source": self._clean_text(item.findtext("source") or url.split("/")[2]),
                        "url": (item.findtext("link") or "").strip(),
                        "published_at": self._clean_text(item.findtext("pubDate") or ""),
                    })
                if articles:
                    return {
                        "status": "ok",
                        "total": len(articles),
                        "articles": articles,
                        "source": "rss",
                    }
            except Exception as e:
                last_err = e
                continue
        return {
            "status": "error",
            "message": f"Не удалось получить новости без ключа (нужен интернет/RSS): {last_err or 'источники недоступны'}",
        }

    def get_top_headlines(self, country: str = "ru", category: str = "general", page_size: int = 5) -> Dict:
        """Получить главные новости (NewsAPI или RSS fallback без ключа)."""
        cache_key = f"news_{country}_{category}_{page_size}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        if self.api_key:
            try:
                response = requests.get(
                    f"{self.base_url}/top-headlines",
                    params={
                        "country": country, "category": category,
                        "pageSize": page_size, "apiKey": self.api_key,
                    },
                    timeout=10,
                )
                response.raise_for_status()
                data = response.json()
                articles = []
                for article in data.get("articles", []):
                    articles.append({
                        "title": article.get("title", ""),
                        "description": article.get("description", ""),
                        "source": article.get("source", {}).get("name", ""),
                        "url": article.get("url", ""),
                        "published_at": article.get("publishedAt", ""),
                    })
                result = {
                    "status": "ok",
                    "total": data.get("totalResults", 0),
                    "articles": articles,
                    "source": "newsapi",
                }
                self._cache_put(cache_key, result)
                return result
            except Exception as e:
                self.logger.warning(f"NewsAPI недоступен ({e}), пробую RSS")

        result = self._fetch_rss(category, page_size)
        if result.get("status") == "ok":
            self._cache_put(cache_key, result)
        return result

    def get_tech_news(self, page_size: int = 5) -> Dict:
        return self.get_top_headlines(country="ru", category="technology", page_size=page_size)

    def get_business_news(self, page_size: int = 5) -> Dict:
        return self.get_top_headlines(country="ru", category="business", page_size=page_size)

    def get_sports_news(self, page_size: int = 5) -> Dict:
        return self.get_top_headlines(country="ru", category="sports", page_size=page_size)

    def format_news_message(self, news: Dict, max_items: int = 3) -> str:
        if news.get("status") != "ok":
            return news.get("message", "Новости недоступны")
        if not news.get("articles"):
            return "Новости не найдены"
        message = f"Главные новости ({news.get('total', len(news['articles']))} всего):\n\n"
        for i, article in enumerate(news["articles"][:max_items], 1):
            message += f"{i}. {article['title']}\n"
            if article.get("description"):
                message += f"   {article['description'][:100]}...\n"
            if article.get("source"):
                message += f"   Источник: {article['source']}\n\n"
        return message

    def get_news(self, country: str = "ru", category: str = "general", page_size: int = 5) -> Dict:
        return self.get_top_headlines(country, category, page_size)

    def search_news(self, query: str, page_size: int = 5) -> Dict:
        """Поиск новостей по запросу (NewsAPI или фильтр RSS)."""
        if not self.api_key:
            rss = self._fetch_rss("general", page_size * 3)
            if rss.get("status") != "ok":
                return rss
            q = query.lower()
            matches = [
                a for a in rss.get("articles", [])
                if q in (a.get("title", "") + " " + a.get("description", "")).lower()
            ]
            return {"status": "ok", "total": len(matches), "articles": matches[:page_size], "source": "rss"}
        try:
            response = requests.get(
                f"{self.base_url}/everything",
                params={"q": query, "pageSize": page_size, "sortBy": "publishedAt", "apiKey": self.api_key},
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()
            articles = []
            for article in data.get("articles", []):
                articles.append({
                    "title": article.get("title", ""),
                    "description": article.get("description", ""),
                    "source": article.get("source", {}).get("name", ""),
                    "url": article.get("url", ""),
                })
            return {"status": "ok", "total": data.get("totalResults", 0), "articles": articles, "source": "newsapi"}
        except Exception as e:
            self.logger.error(f"Ошибка поиска новостей: {e}")
            return {"status": "error", "message": str(e)}
