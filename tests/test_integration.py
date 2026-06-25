#!/usr/bin/env python3
"""
集成测试 v3：完整链路 LLM → cap → 验证
"""
import sys, os
sys.path.insert(0, '/root/bookmarkhub-ai-organizer')
from llm_classify import classify_batch
from organizer import _enforce_category_cap

# 真实场景：30 个书签
TEST_BOOKMARKS = [
    {"url": "https://unmineable.com/?coin=DOGE", "title": "Unmineable - Mine DOGE", "domain": "unmineable.com", "description": "Mine crypto"},
    {"url": "https://www.rhy.com/wallet", "title": "RHYMine Wallet", "domain": "rhy.com", "description": "Crypto wallet"},
    {"url": "https://www.binance.com", "title": "Binance Exchange", "domain": "binance.com", "description": "Crypto exchange"},
    {"url": "https://metamask.io", "title": "MetaMask", "domain": "metamask.io", "description": "Ethereum wallet"},
    {"url": "https://etherscan.io", "title": "Etherscan", "domain": "etherscan.io", "description": "Blockchain explorer"},
    {"url": "https://www.okx.com", "title": "OKX", "domain": "okx.com", "description": "Crypto"},
    {"url": "https://chat.openai.com", "title": "ChatGPT", "domain": "openai.com", "description": "AI chat"},
    {"url": "https://www.anthropic.com", "title": "Claude AI", "domain": "anthropic.com", "description": "AI assistant"},
    {"url": "https://midjourney.com", "title": "Midjourney", "domain": "midjourney.com", "description": "AI image generation"},
    {"url": "https://www.cursor.com", "title": "Cursor - AI Code Editor", "domain": "cursor.com", "description": "AI coding"},
    {"url": "https://github.com", "title": "GitHub", "domain": "github.com", "description": "Code hosting"},
    {"url": "https://stackoverflow.com", "title": "Stack Overflow", "domain": "stackoverflow.com", "description": "Programming Q&A"},
    {"url": "https://developer.mozilla.org", "title": "MDN Web Docs", "domain": "developer.mozilla.org", "description": "Web docs"},
    {"url": "https://www.youtube.com", "title": "YouTube", "domain": "youtube.com", "description": "Videos"},
    {"url": "https://www.bilibili.com", "title": "Bilibili", "domain": "bilibili.com", "description": "Videos"},
    {"url": "https://www.netflix.com", "title": "Netflix", "domain": "netflix.com", "description": "Streaming"},
    {"url": "https://www.tiktok.com", "title": "TikTok", "domain": "tiktok.com", "description": "Short videos"},
    {"url": "https://twitter.com", "title": "Twitter", "domain": "twitter.com", "description": "Social"},
    {"url": "https://www.xiaohongshu.com", "title": "小红书", "domain": "xiaohongshu.com", "description": "Lifestyle social"},
    {"url": "https://www.zhihu.com", "title": "知乎", "domain": "zhihu.com", "description": "Q&A"},
    {"url": "https://www.canva.com", "title": "Canva", "domain": "canva.com", "description": "Online design"},
    {"url": "https://www.remove.bg", "title": "Remove Background", "domain": "remove.bg", "description": "Image tool"},
    {"url": "https://trello.com", "title": "Trello", "domain": "trello.com", "description": "Project management"},
    {"url": "https://www.notion.so", "title": "Notion", "domain": "notion.so", "description": "Notes"},
    {"url": "https://www.coursera.org", "title": "Coursera", "domain": "coursera.org", "description": "Online courses"},
    {"url": "https://www.taobao.com", "title": "淘宝", "domain": "taobao.com", "description": "Shopping"},
    {"url": "https://www.bbc.com/news", "title": "BBC News", "domain": "bbc.com", "description": "News"},
    {"url": "https://www.meituan.com", "title": "美团", "domain": "meituan.com", "description": "Food delivery"},
    {"url": "https://www.12306.cn", "title": "12306", "domain": "12306.cn", "description": "Train tickets"},
    {"url": "https://example-random-site-xyz.com", "title": "Random Site", "domain": "example-random-site-xyz.com", "description": ""},
]

API_KEY = os.environ.get("MINIMAX_API_KEY", "")
if not API_KEY:
    print("❌ 未找到 MINIMAX_API_KEY 环境变量")
    sys.exit(1)

print(f"=== 测试 {len(TEST_BOOKMARKS)} 个书签（完整链路）===\n")

# 步骤 1：LLM 分类
print("步骤 1: 调用 LLM 分类...")
result = classify_batch(TEST_BOOKMARKS, API_KEY)

from collections import Counter
cats = [item["category"] for item in result]
counter = Counter(cats)
print(f"  LLM 产出: {len(counter)} 个分类")
for cat, count in sorted(counter.items(), key=lambda x: -x[1]):
    print(f"    {cat:<10} {count} 个")

# 步骤 2：cap 强制 ≤10
print("\n步骤 2: cap 强制 ≤10...")
result_capped = _enforce_category_cap(result)
cats_capped = [item["category"] for item in result_capped]
counter_capped = Counter(cats_capped)
print(f"  cap 后: {len(counter_capped)} 个分类")
for cat, count in sorted(counter_capped.items(), key=lambda x: -x[1]):
    print(f"    {cat:<10} {count} 个")

# 步骤 3：验证
print("\n=== 验证 ===")
import re
all_valid = all(re.match(r'^[\u4e00-\u9fff\s0-9A-Za-z]{1,12}$', c) for c in cats_capped)
under_10 = len(counter_capped) <= 10
print(f"全部合法分类名: {'✅' if all_valid else '❌'}")
print(f"≤10 分类:      {'✅' if under_10 else '❌'}")

# 聚合验证
crypto_urls = ["unmineable.com", "rhy.com", "binance.com", "metamask.io", "etherscan.io", "okx.com"]
crypto_cats = set(item["category"] for item in result_capped if any(d in item["url"] for d in crypto_urls))
print(f"加密货币聚合: {crypto_cats} {'✅' if len(crypto_cats) <= 1 else '❌'}")

ai_urls = ["openai.com", "anthropic.com", "midjourney.com", "cursor.com"]
ai_cats = set(item["category"] for item in result_capped if any(d in item["url"] for d in ai_urls))
print(f"AI 工具聚合:  {ai_cats} {'✅' if len(ai_cats) <= 1 else '❌'}")

video_urls = ["youtube.com", "bilibili.com", "netflix.com", "tiktok.com"]
video_cats = set(item["category"] for item in result_capped if any(d in item["url"] for d in video_urls))
print(f"视频聚合:    {video_cats} {'✅' if len(video_cats) <= 1 else '❌'}")

dev_urls = ["github.com", "stackoverflow.com", "developer.mozilla.org"]
dev_cats = set(item["category"] for item in result_capped if any(d in item["url"] for d in dev_urls))
print(f"编程聚合:    {dev_cats} {'✅' if len(dev_cats) <= 1 else '❌'}")

social_urls = ["twitter.com", "xiaohongshu.com", "zhihu.com"]
social_cats = set(item["category"] for item in result_capped if any(d in item["url"] for d in social_urls))
print(f"社交聚合:    {social_cats} {'✅' if len(social_cats) <= 1 else '❌'}")

tool_urls = ["canva.com", "remove.bg", "trello.com", "notion.so"]
tool_cats = set(item["category"] for item in result_capped if any(d in item["url"] for d in tool_urls))
print(f"在线工具聚合: {tool_cats} {'✅' if len(tool_cats) <= 1 else '❌'}")

print()
passed = all_valid and under_10 and len(crypto_cats) <= 1 and len(ai_cats) <= 1 and \
         len(video_cats) <= 1 and len(dev_cats) <= 1 and len(social_cats) <= 1 and len(tool_cats) <= 1
if passed:
    print("🎉 集成测试全通过！新规则 + cap 完美工作")
else:
    print("⚠️ 有失败")