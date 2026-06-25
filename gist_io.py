"""
Gist 读写模块
- get_gist_content: 读取 Gist 文件内容
- update_gist_content: 更新 Gist 文件内容
"""
import requests
from typing import Optional, Tuple, Dict, Any

GITHUB_API = "https://api.github.com"
TIMEOUT = 30


def get_gist_content(gist_id: str, file_name: str, token: str) -> Tuple[Optional[str], Optional[str]]:
    """
    读取 Gist 中指定文件的内容。
    返回: (content, None) 成功 / (None, error_message) 失败
    """
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        resp = requests.get(f"{GITHUB_API}/gists/{gist_id}", headers=headers, timeout=TIMEOUT)
        if resp.status_code != 200:
            return None, f"HTTP {resp.status_code}: {resp.text[:200]}"
        data = resp.json()
        files = data.get("files") or {}
        if file_name not in files:
            return None, f"File '{file_name}' not found in gist"
        gist_file = files[file_name]
        if gist_file.get("truncated"):
            # 文件过大，需要从 raw_url 拉取
            raw_url = gist_file.get("raw_url")
            if not raw_url:
                return None, "File is truncated but no raw_url provided"
            raw_resp = requests.get(raw_url, timeout=TIMEOUT)
            if raw_resp.status_code != 200:
                return None, f"Failed to fetch raw file: HTTP {raw_resp.status_code}"
            return raw_resp.text, None
        return gist_file.get("content"), None
    except Exception as e:
        return None, f"Exception: {str(e)}"


def update_gist_content(gist_id: str, file_name: str, content: str, token: str, description: str = "") -> Tuple[bool, Optional[str]]:
    """
    更新 Gist 中指定文件的内容。
    返回: (True, None) 成功 / (False, error_message) 失败
    """
    try:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json;charset=utf-8",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        payload = {
            "files": {
                file_name: {
                    "content": content
                }
            }
        }
        if description:
            payload["description"] = description
        resp = requests.patch(
            f"{GITHUB_API}/gists/{gist_id}",
            headers=headers,
            json=payload,
            timeout=TIMEOUT,
        )
        if resp.status_code not in (200, 201):
            return False, f"HTTP {resp.status_code}: {resp.text[:200]}"
        return True, None
    except Exception as e:
        return False, f"Exception: {str(e)}"
