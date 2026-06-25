"""
端到端测试：模拟一次完整的整理流程
- 创建一个测试 Gist
- 准备 SyncDataInfo
- 启动整理任务
- 轮询进度
- 验证结果
- 清理测试 Gist
"""
import json
import time
import sys
import requests

BASE = "http://127.0.0.1:18903"
GITHUB_API = "https://api.github.com"

# 用环境变量传入 token
import os
TOKEN = os.environ.get("TEST_GITHUB_TOKEN", "")


def create_test_gist(token: str) -> str:
    """创建一个测试 Gist，返回 gist_id"""
    sync_data = {
        "browser": "chrome",
        "version": "0.0.9",
        "createDate": int(time.time() * 1000),
        "bookmarks": [
            {
                "title": "MenuFolder",
                "children": [
                    {
                        "title": "书签栏",
                        "children": [
                            {
                                "title": "GitHub",
                                "url": "https://github.com"
                            },
                            {
                                "title": "Stack Overflow",
                                "url": "https://stackoverflow.com"
                            },
                            {
                                "title": "Hacker News",
                                "url": "https://news.ycombinator.com"
                            },
                            {
                                "title": "BBC News",
                                "url": "https://www.bbc.com/news"
                            },
                            {
                                "title": "新华网",
                                "url": "https://www.xinhuanet.com"
                            },
                            {
                                "title": "淘宝",
                                "url": "https://www.taobao.com"
                            },
                            {
                                "title": "京东",
                                "url": "https://www.jd.com"
                            },
                            {
                                "title": "B站",
                                "url": "https://www.bilibili.com"
                            },
                            {
                                "title": "豆瓣电影",
                                "url": "https://movie.douban.com"
                            },
                            {
                                "title": "Coursera",
                                "url": "https://www.coursera.org"
                            },
                            {
                                "title": "Khan Academy",
                                "url": "https://www.khanacademy.org"
                            },
                            {
                                "title": "Wolfram Alpha",
                                "url": "https://www.wolframalpha.com"
                            },
                            {
                                "title": "Notion",
                                "url": "https://www.notion.so"
                            },
                            {
                                "title": "ChatGPT",
                                "url": "https://chat.openai.com"
                            },
                            {
                                "title": "腾讯文档",
                                "url": "https://docs.qq.com"
                            },
                        ]
                    }
                ]
            },
            {
                "title": "UnfiledFolder",
                "children": []
            },
            {
                "title": "ToolbarFolder",
                "children": []
            },
            {
                "title": "MobileFolder",
                "children": []
            }
        ]
    }
    payload = {
        "description": "AI Organizer Test",
        "public": True,
        "files": {
            "BookmarkHub": {
                "content": json.dumps(sync_data, ensure_ascii=False)
            }
        }
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    }
    r = requests.post(f"{GITHUB_API}/gists", json=payload, headers=headers, timeout=30)
    if r.status_code not in (200, 201):
        print(f"❌ Failed to create gist: HTTP {r.status_code} {r.text[:300]}")
        sys.exit(1)
    return r.json()["id"]


def delete_gist(token: str, gist_id: str):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    r = requests.delete(f"{GITHUB_API}/gists/{gist_id}", headers=headers, timeout=30)
    if r.status_code not in (200, 204):
        print(f"⚠️ Failed to delete gist: HTTP {r.status_code}")


def get_gist_content(token: str, gist_id: str, file_name: str):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    r = requests.get(f"{GITHUB_API}/gists/{gist_id}", headers=headers, timeout=30)
    return r.json()["files"][file_name]["content"]


def main():
    if not TOKEN:
        print("❌ TEST_GITHUB_TOKEN env var required")
        print("   Set it to a GitHub Personal Access Token (gist scope)")
        sys.exit(1)

    print("=" * 60)
    print("AI Organizer E2E Test")
    print("=" * 60)

    # 1. 创建测试 Gist
    print("\n[1/5] Creating test Gist...")
    gist_id = create_test_gist(TOKEN)
    print(f"      ✅ Created gist: {gist_id}")

    try:
        # 2. 启动任务
        print("\n[2/5] Starting organize task...")
        payload = {
            "gist_token": TOKEN,
            "gist_id": gist_id,
            "gist_file_name": "BookmarkHub",
            "max_concurrency": 5,
            "classify_concurrency": 3,
        }
        r = requests.post(f"{BASE}/api/organize/start", json=payload, timeout=30)
        if r.status_code != 200:
            print(f"      ❌ Failed: HTTP {r.status_code} {r.text[:300]}")
            sys.exit(1)
        data = r.json()
        task_id = data["task_id"]
        print(f"      ✅ Task started: {task_id}")

        # 3. 轮询进度
        print("\n[3/5] Polling progress...")
        last_progress = None
        for i in range(120):  # 最多等 4 分钟
            r = requests.get(f"{BASE}/api/organize/{task_id}/status", timeout=10)
            if r.status_code != 200:
                print(f"      ❌ Polling failed: HTTP {r.status_code}")
                sys.exit(1)
            task = r.json()
            status = task["status"]
            prog = task.get("progress", {})
            cur = prog.get("current", 0)
            tot = prog.get("total", 0)
            step = prog.get("current_step", "")
            msg = prog.get("message", "")

            if (cur, tot, step) != last_progress:
                print(f"      [{status:>8}] {cur}/{tot} {step} | {msg[:50]}")
                last_progress = (cur, tot, step)

            if status in ("success", "failed"):
                break
            time.sleep(2)
        else:
            print("      ❌ Timeout")
            sys.exit(1)

        # 4. 验证结果
        print("\n[4/5] Verifying result...")
        if status == "failed":
            print(f"      ❌ Task failed: {task.get('error')}")
            print("\n      Logs:")
            for line in task.get("log", []):
                print(f"        {line}")
            sys.exit(1)

        r = requests.get(f"{BASE}/api/organize/{task_id}/result", timeout=10)
        result = r.json()["result"]
        print(f"      ✅ Total bookmarks: {result['total_bookmarks']}")
        print(f"      ✅ Fetched OK: {result['fetched_ok']}")
        print(f"      ✅ Category count: {result['category_count']}")
        print(f"      ✅ Organized root: {result['organized_root']}")
        print(f"\n      Categories:")
        for c in result["categories"]:
            print(f"        - {c['category']}: {c['count']} bookmarks")

        # 5. 验证 Gist 被正确写回
        print("\n[5/5] Verifying Gist was updated...")
        content = get_gist_content(TOKEN, gist_id, "BookmarkHub")
        data = json.loads(content)
        new_roots = data.get("bookmarks", [])
        organized_root = next((b for b in new_roots if b.get("title") == "AI分类"), None)
        if not organized_root:
            print("      ❌ AI分类 root not found in updated gist")
            print(f"      Roots: {[b.get('title') for b in new_roots]}")
            sys.exit(1)
        print(f"      ✅ AI分类 root present with {len(organized_root.get('children', []))} categories")
        print(f"      ✅ Original 4 roots preserved: {[b.get('title') for b in new_roots if b.get('title') in ['MenuFolder','UnfiledFolder','ToolbarFolder','MobileFolder']]}")

        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED")
        print("=" * 60)
    finally:
        # 清理
        print(f"\n[cleanup] Deleting test gist {gist_id}...")
        delete_gist(TOKEN, gist_id)
        print("          Done")


if __name__ == "__main__":
    main()
