"""
页面抓取模块
- fetch_page_meta: 抓取 URL 的 title 和 description
"""
import re
import requests
from typing import Optional, Tuple, Dict
from urllib.parse import urlparse

TIMEOUT = 12  # 单页面超时（秒）
MAX_BYTES = 200_000  # 最多读取 200KB，避免下载大文件

REQ_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
}


def _clean(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _extract_title(soup) -> str:
    # 优先级: og:title > twitter:title > <title>
    for attr, key in [("property", "og:title"), ("name", "twitter:title")]:
        tag = soup.find("meta", attrs={attr: key})
        if tag and tag.get("content"):
            return _clean(tag["content"])
    if soup.title and soup.title.string:
        return _clean(soup.title.string)
    return ""


def _extract_description(soup) -> str:
    # 优先级: og:description > description > twitter:description
    for attr, key in [
        ("property", "og:description"),
        ("name", "description"),
        ("name", "twitter:description"),
    ]:
        tag = soup.find("meta", attrs={attr: key})
        if tag and tag.get("content"):
            return _clean(tag["content"])
    return ""


def fetch_page_meta(url: str) -> Tuple[Dict[str, str], Optional[str]]:
    """
    抓取 URL 的 title / description。
    返回: ({"title": ..., "description": ..., "domain": ...}, None) 成功
          ({"title": ..., "description": "", "domain": ...}, error) 部分失败
    """
    domain = ""
    try:
        domain = urlparse(url).netloc.replace("www.", "")
    except Exception:
        pass

    base = {"title": "", "description": "", "domain": domain}

    # 协议不是 http/https 直接跳过
    if not url.startswith(("http://", "https://")):
        return base, "Unsupported protocol"

    try:
        resp = requests.get(
            url,
            headers=REQ_HEADERS,
            timeout=TIMEOUT,
            allow_redirects=True,
            stream=True,
        )
        # 限流大小
        content = b""
        for chunk in resp.iter_content(chunk_size=8192):
            content += chunk
            if len(content) >= MAX_BYTES:
                break
        # 只看 html
        ctype = resp.headers.get("Content-Type", "").lower()
        if "html" not in ctype and "xml" not in ctype and len(content) < 200:
            return base, f"Non-HTML content: {ctype}"

        # 编码猜测
        resp.encoding = resp.apparent_encoding or resp.encoding

        # 解析
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(content, "html.parser", from_encoding="utf-8", features="lxml")

        base["title"] = _extract_title(soup)[:300]
        base["description"] = _extract_description(soup)[:500]

        if not base["title"]:
            # fallback: h1
            h1 = soup.find("h1")
            if h1:
                base["title"] = _clean(h1.get_text())[:300]
        return base, None
    except requests.exceptions.Timeout:
        return base, "Timeout"
    except requests.exceptions.SSLError:
        return base, "SSL Error"
    except requests.exceptions.ConnectionError:
        return base, "Connection Error"
    except Exception as e:
        return base, f"{type(e).__name__}: {str(e)[:100]}"
