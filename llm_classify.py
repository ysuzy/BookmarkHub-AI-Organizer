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


SYSTEM_PROMPT = """你是书签整理助手。你的任务是根据书签的标题、URL、域名和网站描述，把每个书签分到【下面 10 个固定大类之一】。

【10 个固定大类】（必须从这 10 个中选一个，不允许自创分类名）：
  1. 技术开发   - 编程语言、框架、GitHub/GitLab、Stack Overflow、API 文档、开发者工具
  2. AI 工具    - AI 聊天（ChatGPT/Claude/通义）、AI 绘画、AI 编程、AI 写作、AI 导航等所有 AI 相关
  3. 学习教育   - 在线课程、教程、文档、词典、学术、考研、外语、学校
  4. 在线工具   - 格式转换、压缩、在线编辑器、计算器、临时邮箱、网盘等通用工具
  5. 社交媒体   - Twitter/X、微博、知乎、小红书、抖音、YouTube、Telegram、Discord
  6. 娱乐休闲   - 视频（B站/Netflix）、游戏、音乐、图片/GIF、表情包、小说、漫画
  7. 购物消费   - 京东/淘宝/拼多多/Amazon、电商比价、优惠、快递查询
  8. 金融理财   - 银行、股票、基金、加密货币（含钱包/交易所/矿池/链上工具）、保险、记账
  9. 新闻资讯   - 新闻媒体、博客、RSS、专栏、播客
 10. 生活服务   - 美食、外卖、出行（12306/地图/打车）、天气、健康、政府、招聘、房产

【严格规则】：
1. **必须从上面 10 个里选一个**，分类名要完全一致，不要自创、不要写"其他"除非实在无法归类。
2. **一个 URL 只能对应一个分类**（最重要！禁止对同一 URL 返回多个分类）。如果觉得某个书签既像 A 又像 B，选**最贴切的一个**。
3. **大类聚合**：所有相似主题必须合并。例如：
   - https://unmineable.com/?coin=DOGE 和 https://www.rhy.com/wallet 都是【金融理财-加密货币】→ 统一归"金融理财"
   - 所有 AI 相关的（ChatGPT、Midjourney、Cursor）→ 统一归"AI 工具"
   - 所有视频（YouTube/B站/Netflix）→ 统一归"娱乐休闲"
   - 所有网盘/在线工具/转换器 → 统一归"在线工具"
   - 不要按"具体子主题"拆（如不要拆出"加密货币钱包"、"加密货币挖矿"，直接归"金融理财"）。
4. **粒度原则**：以"用户一眼能看出这个文件夹里放什么"为准，宁可一类多装，不要拆得碎。
5. **确实无法归类**（极少见）→ "其他"。
6. **只返回 JSON 数组**，不要任何其他文字、解释或 markdown 代码块标记。

返回格式（严格 JSON 数组）：
[
  {"url": "https://github.com/...", "category": "技术开发"},
  {"url": "https://unmineable.com/?coin=DOGE", "category": "金融理财"},
  {"url": "https://www.rhy.com/wallet", "category": "金融理财"}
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


# LLM 提示词中允许的分类名（用于把 LLM 偶尔的偏差归一化）
ALLOWED_CATEGORIES = {
    "技术开发", "AI 工具", "学习教育", "在线工具", "社交媒体",
    "娱乐休闲", "购物消费", "金融理财", "新闻资讯", "生活服务", "其他",
}

# 把 LLM 偶尔输出的"近义/英文"归一化到 10 大类
_CATEGORY_ALIAS = {
    # 英文 → 中文
    "tech": "技术开发", "technology": "技术开发", "dev": "技术开发", "development": "技术开发",
    "ai": "AI 工具", "ai tools": "AI 工具", "artificial intelligence": "AI 工具",
    "learning": "学习教育", "education": "学习教育", "study": "学习教育", "tutorial": "学习教育",
    "tools": "在线工具", "utilities": "在线工具", "online tools": "在线工具", "utility": "在线工具",
    "social": "社交媒体", "social media": "社交媒体",
    "entertainment": "娱乐休闲", "fun": "娱乐休闲", "videos": "娱乐休闲", "games": "娱乐休闲",
    "shopping": "购物消费", "shop": "购物消费", "ecommerce": "购物消费", "e-commerce": "购物消费",
    "finance": "金融理财", "financial": "金融理财", "crypto": "金融理财", "cryptocurrency": "金融理财",
    "news": "新闻资讯", "blog": "新闻资讯", "blogs": "新闻资讯",
    "lifestyle": "生活服务", "life": "生活服务", "services": "生活服务",
    "other": "其他", "others": "其他", "misc": "其他", "miscellaneous": "其他",
}


def _normalize_category(cat: str) -> str:
    """把 LLM 输出的分类名归一化到 10 大类之一。完全无法识别时返回"其他"。"""
    if not cat:
        return "其他"
    s = str(cat).strip().strip('"\'`')
    if not s:
        return "其他"
    if s in ALLOWED_CATEGORIES:
        return s
    s_low = s.lower().strip()
    if s_low in _CATEGORY_ALIAS:
        return _CATEGORY_ALIAS[s_low]
    # 部分匹配（LLM 偶尔加修饰词，如"金融理财(加密货币)"）
    for allowed in ALLOWED_CATEGORIES:
        if allowed in s or s in allowed:
            return allowed
    # 关键词兜底
    if any(kw in s for kw in ("AI", "人工智能", "GPT", "ChatGPT", "Claude", "大模型", "LLM")):
        return "AI 工具"
    if any(kw in s for kw in ("加密", "钱包", "矿池", "交易", "区块链", "币", "钱包")):
        return "金融理财"
    if any(kw in s for kw in ("GitHub", "Stack Overflow", "API", "开发", "编程", "代码", "SDK")):
        return "技术开发"
    if any(kw in s for kw in ("YouTube", "B站", "哔哩", "Netflix", "视频", "游戏", "音乐", "小说", "漫画")):
        return "娱乐休闲"
    if any(kw in s for kw in ("Twitter", "微博", "知乎", "抖音", "小红书", "Telegram", "Discord", "社交")):
        return "社交媒体"
    if any(kw in s for kw in ("教程", "课程", "学习", "教育", "文档", "考研", "MOOC")):
        return "学习教育"
    if any(kw in s for kw in ("新闻", "媒体", "博客", "播客", "RSS")):
        return "新闻资讯"
    if any(kw in s for kw in ("购物", "淘宝", "京东", "拼多多", "Amazon", "电商", "优惠", "快递")):
        return "购物消费"
    if any(kw in s for kw in ("工具", "转换", "网盘", "在线", "压缩", "计算器", "邮箱")):
        return "在线工具"
    if any(kw in s for kw in ("生活", "外卖", "出行", "地图", "天气", "健康", "政府", "招聘", "房产", "美食", "旅行", "购票", "12306", "打车", "Boss", "拉勾", "求职", "简历")):
        return "生活服务"
    return "其他"


def _sanitize_category(cat: str) -> str:
    """清理分类名：去空白、去引号、限制长度、归一化到 10 大类"""
    if not cat:
        return "其他"
    s = str(cat).strip().strip('"\'`')
    # 先归一化（这一步会把超过 10 大类的名字映射回 10 大类）
    s = _normalize_category(s)
    # 限制长度（10 大类最长 4 字，不会截断）
    if len(s) > 12:
        s = s[:12]
    return s or "其他"
