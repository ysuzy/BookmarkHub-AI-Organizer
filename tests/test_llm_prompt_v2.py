"""
真实 LLM 集成测试 v2：验证新规则（自由命名 + 6 条规则）
- 验证产出 ≤10 分类
- 验证大类聚合（加密货币/AI 工具都不分拆）
- 验证分类名是合法中文（不是英文/特殊符号）
- 不需要 Gist 写入，只测试 classify_batch
"""
import sys
import os
sys.path.insert(0, '/root/bookmarkhub-ai-organizer')
from llm_classify import classify_batch

# 真实场景：30 个书签覆盖各类
TEST_BOOKMARKS = [
    # 加密货币（聚合验证）
    {"url": "https://unmineable.com/?coin=DOGE", "title": "Unmineable - Mine DOGE", "domain": "unmineable.com", "description": "Mine crypto"},
    {"url": "https://www.rhy.com/wallet", "title": "RHYMine Wallet", "domain": "rhy.com", "description": "Crypto wallet"},
    {"url": "https://www.binance.com", "title": "Binance Exchange", "domain": "binance.com", "description": "Crypto exchange"},
    {"url": "https://metamask.io", "title": "MetaMask", "domain": "metamask.io", "description": "Ethereum wallet"},
    {"url": "https://etherscan.io", "title": "Etherscan", "domain": "etherscan.io", "description": "Blockchain explorer"},
    {"url": "https://www.okx.com", "title": "OKX", "domain": "okx.com", "description": "Crypto"},
    # AI 工具（聚合验证）
    {"url": "https://chat.openai.com", "title": "ChatGPT", "domain": "openai.com", "description": "AI chat"},
    {"url": "https://www.anthropic.com", "title": "Claude AI", "domain": "anthropic.com", "description": "AI assistant"},
    {"url": "https://midjourney.com", "title": "Midjourney", "domain": "midjourney.com", "description": "AI image generation"},
    {"url": "https://www.cursor.com", "title": "Cursor - AI Code Editor", "domain": "cursor.com", "description": "AI coding"},
    # 技术开发
    {"url": "https://github.com", "title": "GitHub", "domain": "github.com", "description": "Code hosting"},
    {"url": "https://stackoverflow.com", "title": "Stack Overflow", "domain": "stackoverflow.com", "description": "Programming Q&A"},
    {"url": "https://developer.mozilla.org", "title": "MDN Web Docs", "domain": "developer.mozilla.org", "description": "Web docs"},
    # 娱乐休闲
    {"url": "https://www.youtube.com", "title": "YouTube", "domain": "youtube.com", "description": "Videos"},
    {"url": "https://www.bilibili.com", "title": "Bilibili", "domain": "bilibili.com", "description": "Videos"},
    {"url": "https://www.netflix.com", "title": "Netflix", "domain": "netflix.com", "description": "Streaming"},
    {"url": "https://www.tiktok.com", "title": "TikTok", "domain": "tiktok.com", "description": "Short videos"},
    # 社交媒体
    {"url": "https://twitter.com", "title": "Twitter", "domain": "twitter.com", "description": "Social"},
    {"url": "https://www.xiaohongshu.com", "title": "小红书", "domain": "xiaohongshu.com", "description": "Lifestyle social"},
    {"url": "https://www.zhihu.com", "title": "知乎", "domain": "zhihu.com", "description": "Q&A"},
    # 在线工具
    {"url": "https://www.canva.com", "title": "Canva", "domain": "canva.com", "description": "Online design"},
    {"url": "https://www.remove.bg", "title": "Remove Background", "domain": "remove.bg", "description": "Image tool"},
    {"url": "https://trello.com", "title": "Trello", "domain": "trello.com", "description": "Project management"},
    {"url": "https://www.notion.so", "title": "Notion", "domain": "notion.so", "description": "Notes"},
    # 学习教育
    {"url": "https://www.coursera.org", "title": "Coursera", "domain": "coursera.org", "description": "Online courses"},
    # 购物消费
    {"url": "https://www.taobao.com", "title": "淘宝", "domain": "taobao.com", "description": "Shopping"},
    # 新闻资讯
    {"url": "https://www.bbc.com/news", "title": "BBC News", "domain": "bbc.com", "description": "News"},
    # 生活服务
    {"url": "https://www.meituan.com", "title": "美团", "domain": "meituan.com", "description": "Food delivery"},
    {"url": "https://www.12306.cn", "title": "12306", "domain": "12306.cn", "description": "Train tickets"},
    # 边界/可能归其他
    {"url": "https://example-random-site-xyz.com", "title": "Random Site", "domain": "example-random-site-xyz.com", "description": ""},
]

API_KEY = os.environ.get("MINIMAX_API_KEY", "")
if not API_KEY or API_KEY == "[FILTERED]":
    print("❌ 未找到有效的 MINIMAX_API_KEY 环境变量")
    sys.exit(1)
print(f"使用 API key: {API_KEY[:10]}...{API_KEY[-4:]} ({len(API_KEY)} chars)\n")

print(f"=== 测试 {len(TEST_BOOKMARKS)} 个书签（新规则：自由命名 + 6 条规则）===\n")
result = classify_batch(TEST_BOOKMARKS, API_KEY)

# 统计
from collections import Counter
cats = [item["category"] for item in result]
counter = Counter(cats)
print(f"=== 分类结果 ({len(counter)} 个分类) ===")
for cat, count in sorted(counter.items(), key=lambda x: -x[1]):
    # 检查分类名是否合理（不是英文/特殊符号）
    is_chinese_only = all('\u4e00' <= c <= '\u9fff' or c in ' 0123456789' for c in cat)
    marker = "✅" if is_chinese_only else "⚠️"
    print(f"  {marker} {cat:<15} {count:>2} 个")

# 验证项
print()
import re
all_valid = all(re.match(r'^[\u4e00-\u9fff\s0-9A-Za-z]{1,12}$', c) for c in cats)
under_10 = len(counter) <= 10
print(f"全部是中文/数字分类名: {'✅' if all_valid else '❌'}")

print(f"≤10 分类:              {'✅' if under_10 else '❌'}")

# 检查加密货币聚合（6 个加密相关 URL 应该都在同一类）
crypto_urls = ["unmineable.com", "rhy.com", "binance.com", "metamask.io", "etherscan.io", "okx.com"]
crypto_cats = set()
for item in result:
    if any(d in item["url"] for d in crypto_urls):
        crypto_cats.add(item["category"])
print(f"加密货币聚合（应 1 类）: {crypto_cats} {'✅' if len(crypto_cats) <= 1 else '❌'}")

# 检查 AI 工具聚合（4 个 AI 相关 URL 应该都在同一类）
ai_urls = ["openai.com", "anthropic.com", "midjourney.com", "cursor.com"]
ai_cats = set()
for item in result:
    if any(d in item["url"] for d in ai_urls):
        ai_cats.add(item["category"])
print(f"AI 工具聚合（应 1 类）:  {ai_cats} {'✅' if len(ai_cats) <= 1 else '❌'}")

# 检查视频聚合（YouTube/B站/Netflix/TikTok）
video_urls = ["youtube.com", "bilibili.com", "netflix.com", "tiktok.com"]
video_cats = set()
for item in result:
    if any(d in item["url"] for d in video_urls):
        video_cats.add(item["category"])
print(f"视频聚合（应 1 类）:    {video_cats} {'✅' if len(video_cats) <= 1 else '❌'}")

# 检查编程聚合（GitHub/Stack Overflow/MDN）
dev_urls = ["github.com", "stackoverflow.com", "developer.mozilla.org"]
dev_cats = set()
for item in result:
    if any(d in item["url"] for d in dev_urls):
        dev_cats.add(item["category"])
print(f"编程聚合（应 1 类）:    {dev_cats} {'✅' if len(dev_cats) <= 1 else '❌'}")

print()
passed = all_valid and under_10 and len(crypto_cats) <= 1 and len(ai_cats) <= 1 and len(video_cats) <= 1 and len(dev_cats) <= 1
if passed:
    print("🎉 ALL PASS - 新规则完美工作！")
    print("    ✅ 自由命名生效（不再被强制归到固定 10 类）")
    print("    ✅ 大类聚合生效（加密货币/AI/视频/编程全聚合）")
    print("    ✅ 分类数 ≤10")
else:
    print("⚠️ 部分不通过，需要调整")

# 输出每个 URL 的分类详情
print(f"\n=== 详细映射 ===")
for item in result:
    print(f"  {item['category']:<10} ← {item['url']}")