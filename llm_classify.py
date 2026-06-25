"""
MiniMax LLM 分类模块
- classify_batch: 批量给书签分类（自由创建分类名）
"""
import json
import time
import requests
from typing import List, Dict, Any, Optional

MINIMAX_API = "https://api.minimax.chat/v1/text/chatcompletion_v2"
MINIMAX_MODEL = "abab6.5s-chat"
MINIMAX_TIMEOUT = 60


SYSTEM_PROMPT = """你是书签整理助手。你的任务是根据书签的标题、URL、域名和网站描述，**自动创建合适的中文分类名**，并把每个书签分到一个分类里。

【核心规则】：
1. **类别聚合（最重要！）**：有相关性的尽可能分到同一个大类
   - 所有加密货币相关的（钱包、交易所、行情、挖矿、链上工具、币圈资讯）→ 统一归到一个分类（如"加密货币"）
   - 所有 AI 相关的（ChatGPT、Claude、AI 绘画、AI 编程、AI 写作）→ 统一归到一个分类（如"AI 工具"）
   - 所有视频/影视相关的（YouTube、B站、Netflix、抖音视频）→ 统一归"视频娱乐"或"娱乐"
   - 所有网盘/格式转换/在线编辑器/压缩/临时邮箱 → 统一归"在线工具"
   - 所有编程相关的（GitHub、Stack Overflow、API 文档、IDE、开发者社区）→ 统一归"编程开发"或"技术开发"
   - 所有新闻/博客/RSS/播客 → 统一归"新闻资讯"
   - 所有社交平台（Twitter、微博、知乎、小红书、Telegram、Discord）→ 统一归"社交媒体"
   - 不要按"具体子主题"拆（如不要拆出"加密货币钱包"、"加密货币挖矿"——直接归顶层大类）
2. **一个 URL 只能对应一个分类**（禁止对同一 URL 返回多个分类）。如果觉得既像 A 又像 B，选**最贴切的一个**
3. **粒度原则**：以"用户一眼能看出这个文件夹里放什么"为准，宁可一类多装，不要拆得碎
4. **分类名要简短**：2-6 个汉字最佳，避免英文/括号/斜杠/特殊符号
5. **确实无法归类**（极少见）→ "其他"
6. **只返回 JSON 数组**，不要任何其他文字、解释或 markdown 代码块标记

【分类命名参考】（仅供启发，不需要严格使用）：
- "AI 工具" / "人工智能"
- "编程开发" / "技术开发"
- "加密货币" / "区块链"
- "在线工具" / "效率工具"
- "视频娱乐" / "娱乐"
- "社交媒体" / "社交"
- "新闻资讯" / "博客"
- "购物消费" / "电商"
- "学习教育" / "学习资源"
- "生活服务" / "生活工具"

返回格式（严格 JSON 数组）：
[
  {"url": "https://github.com/...", "category": "编程开发"},
  {"url": "https://unmineable.com/?coin=DOGE", "category": "加密货币"},
  {"url": "https://www.rhy.com/wallet", "category": "加密货币"},
  {"url": "https://chat.openai.com/", "category": "AI 工具"},
  {"url": "https://www.youtube.com/watch?v=...", "category": "视频娱乐"}
]
"""


def classify_batch(
    bookmarks: List[Dict[str, Any]],
    api_key: str,
    model: str = MINIMAX_MODEL,
) -> List[Dict[str, str]]:
    """
    给一批书签分类。
    bookmarks: [{"url": ..., "title": ..., "domain": ..., "description": ...}, ...]
    返回: [{"url": ..., "category": ...}, ...]
    """
    if not bookmarks:
        return []

    user_content_lines = ["请为以下书签分类（输出严格 JSON 数组）：\n"]
    for i, b in enumerate(bookmarks, 1):
        title = b.get("title") or "(无标题)"
        url = b.get("url") or ""
        domain = b.get("domain") or ""
        desc = b.get("description") or ""
        user_content_lines.append(
            f"{i}. URL: {url}\n   标题: {title}\n   域名: {domain}\n   描述: {desc[:300]}"
        )
    user_content = "\n\n".join(user_content_lines)

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.3,
        "max_tokens": 4096,
        # 注意：MiniMax abab6.5s-chat 不支持 OpenAI 风格的 response_format
        # 直接靠 prompt 约束 + 解析时容错
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_err = None
    for attempt in range(3):
        try:
            resp = requests.post(
                MINIMAX_API,
                headers=headers,
                json=payload,
                timeout=MINIMAX_TIMEOUT,
            )
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
                time.sleep(2 + attempt * 2)
                continue

            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            # 解析 content
            result = _parse_classify_response(content, bookmarks)
            if result is not None:
                return result
            last_err = f"Failed to parse LLM response: {content[:200]}"
            time.sleep(1)
        except Exception as e:
            last_err = f"{type(e).__name__}: {str(e)[:200]}"
            time.sleep(2 + attempt * 2)

    # 失败：全部归到"其他"
    return [{"url": b.get("url", ""), "category": "其他"} for b in bookmarks]


def _parse_classify_response(content: str, bookmarks: List[Dict[str, Any]]) -> Optional[List[Dict[str, str]]]:
    """
    解析 LLM 返回的 JSON。容错处理：
    - 提取 markdown 代码块
    - 兼容 {"results": [...]} / [...] 两种格式
    - 按 URL 匹配回 bookmarks
    """
    if not content:
        return None
    text = content.strip()

    # 去掉 markdown 代码块
    if text.startswith("```"):
        lines = text.split("\n")
        # 找第一行 ```json / ``` 后到下一个 ```
        in_block = False
        json_lines = []
        for line in lines:
            if line.strip().startswith("```") and not in_block:
                in_block = True
                continue
            elif line.strip() == "```" and in_block:
                break
            elif in_block:
                json_lines.append(line)
        text = "\n".join(json_lines).strip()

    try:
        data = json.loads(text)
    except Exception:
        # 尝试找出 JSON 子串
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end != -1 and end > start:
            try:
                data = json.loads(text[start:end + 1])
            except Exception:
                return None
        else:
            return None

    # 兼容 {"results": [...]} 包装
    if isinstance(data, dict):
        for key in ("results", "data", "items", "bookmarks", "classifications"):
            if key in data and isinstance(data[key], list):
                data = data[key]
                break
        else:
            # 找到第一个 list
            for v in data.values():
                if isinstance(v, list):
                    data = v
                    break
            else:
                return None

    if not isinstance(data, list):
        return None

    # 标准化: 提取 url 和 category
    # 重要：如果 LLM 对同一 URL 返回多次（不同分类），只保留最后一次出现的
    # （LLM 通常在最后一行给出"最精确"的判断）
    url_to_cat = {}
    for item in data:
        if not isinstance(item, dict):
            continue
        url = item.get("url") or item.get("URL") or item.get("link") or ""
        cat = item.get("category") or item.get("Category") or item.get("分类") or "其他"
        if url:
            url_to_cat[url] = _sanitize_category(cat)

    # 按 bookmarks 顺序补齐
    result = []
    for b in bookmarks:
        u = b.get("url", "")
        if u in url_to_cat:
            result.append({"url": u, "category": url_to_cat[u]})
        else:
            # 模糊匹配
            matched = False
            for ku, kv in url_to_cat.items():
                if ku and u and (ku in u or u in ku):
                    result.append({"url": u, "category": kv})
                    matched = True
                    break
            if not matched:
                result.append({"url": u, "category": "其他"})

    return result


# LLM 自由命名时，只做基本清理（去引号/去括号/限长），不做硬性归一化
def _clean_category(cat: str) -> str:
    """清理分类名：去空白/去引号/去括号注释/限长/空值兜底为'其他'"""
    import re
    if not cat:
        return "其他"
    s = str(cat).strip().strip('"\'`')
    if not s:
        return "其他"
    # 移除括号内的注释（如"金融理财(加密货币)" → "金融理财"）
    s = re.sub(r'[\(（][^\)）]*[\)）]', '', s).strip()
    # 移除常见分隔符
    s = s.replace('/', ' ').replace('|', ' ').strip()
    # 限长（合理分类名不会超过 12 字）
    if len(s) > 12:
        s = s[:12].strip()
    return s or "其他"


def _sanitize_category(cat: str) -> str:
    """清理分类名：去空白/去引号/去括号注释/限长。LLM 自由命名，不做硬性归一化。"""
    if not cat:
        return "其他"
    s = str(cat).strip().strip('"\'`')
    # 复用 _clean_category 做清理
    return _clean_category(s)
