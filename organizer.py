"""
核心编排逻辑：整理书签
"""
import json
import time
import asyncio
import concurrent.futures
from typing import List, Dict, Any, Tuple
from urllib.parse import urlparse

from gist_io import get_gist_content, update_gist_content
from page_fetcher import fetch_page_meta
from llm_classify import classify_batch
import task_manager as tm

# 5 个标准根（与插件 models.ts 保持一致）
ROOT_TITLES = {"MenuFolder", "ToolbarFolder", "UnfiledFolder", "MobileFolder"}
# 整理专用根（新增第 5 个）
ORGANIZED_ROOT_TITLE = "AI分类"

# 分类数量硬上限（超出则合并到"其他"）
MAX_CATEGORIES = 10


def _walk_bookmarks(nodes: List[Dict], path: List[str] = None) -> List[Dict[str, Any]]:
    """
    递归遍历书签树，收集所有叶子书签。
    返回: [{"url", "title", "domain", "path": "MenuFolder/技术/AI"}, ...]
    """
    if path is None:
        path = []
    leaves = []
    for node in nodes or []:
        title = node.get("title", "")
        url = node.get("url")
        new_path = path + [title] if title else path
        if url and not node.get("children"):
            # 叶子书签
            try:
                domain = urlparse(url).netloc.replace("www.", "")
            except Exception:
                domain = ""
            leaves.append({
                "url": url,
                "title": title,
                "domain": domain,
                "path": "/".join(new_path[:-1]) if len(new_path) > 1 else "",
            })
        if node.get("children"):
            leaves.extend(_walk_bookmarks(node["children"], new_path))
    return leaves


def _organize_to_gist_structure(
    categorized: List[Dict[str, str]],
    existing_bookmarks: List[Dict],
) -> List[Dict]:
    """
    将分类结果转为 Gist 树结构。
    - 找到或创建顶级 `AIOrganized` 根
    - **每次重跑先清空旧子文件夹**（避免同一书签在多个分类下重复）
    - 按 category 分组，每组一个文件夹
    - 按 URL 去重，确保一个 URL 只在一个分类下
    """
    # 找现有的 AIOrganized 根
    organized_root = None
    for node in existing_bookmarks:
        if node.get("title") == ORGANIZED_ROOT_TITLE:
            organized_root = node
            break
    if not organized_root:
        organized_root = {
            "title": ORGANIZED_ROOT_TITLE,
            "children": [],
        }
        existing_bookmarks.append(organized_root)

    # ★ 关键修复：每次重跑先清空旧子文件夹，避免书签在多个旧分类下残留
    # 这保证"一个 URL 只属于一个最新分类"
    organized_root["children"] = []

    # 现有子文件夹清空后，existing_subfolders 也必须清空
    existing_subfolders = {}

    # 按 category 分组前先 dedupe：相同 URL 只保留最后一次的分类
    # （防止 LLM 偶尔重复返回同一 URL）
    seen_urls: Dict[str, Dict[str, str]] = {}
    for item in categorized:
        url = item.get("url", "")
        if not url:
            continue
        seen_urls[url] = item

    by_cat: Dict[str, List[Dict]] = {}
    for item in seen_urls.values():
        cat = item.get("category") or "其他"
        by_cat.setdefault(cat, []).append({
            "title": item.get("bookmark_title", ""),
            "url": item.get("url", ""),
        })

    # 添加文件夹（每个分类一个）
    for cat, items in by_cat.items():
        # 同一 category 内部再次去重（防御性编程）
        seen_in_cat: set = set()
        deduped_items = []
        for it in items:
            u = it.get("url", "")
            if u and u not in seen_in_cat:
                seen_in_cat.add(u)
                deduped_items.append(it)
            elif not u:
                deduped_items.append(it)  # 保留无 URL 的（理论上不应出现）

        folder = {
            "title": cat,
            "children": deduped_items,
        }
        organized_root.setdefault("children", []).append(folder)
        existing_subfolders[cat] = folder

    return existing_bookmarks


def _enforce_category_cap(categorized: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    强制分类数 ≤ MAX_CATEGORIES。
    超限时把"数量最少"的若干个分类合并到"其他"（"其他"本身永远保留 1 个槽位）。
    """
    # 统计每个 category 的数量
    cat_count: Dict[str, int] = {}
    for item in categorized:
        cat_count[item["category"]] = cat_count.get(item["category"], 0) + 1

    if len(cat_count) <= MAX_CATEGORIES:
        return categorized

    # "其他"占 1 个槽位，所以非"其他"分类最多保留 MAX_CATEGORIES - 1 个
    non_other_slots = MAX_CATEGORIES - 1  # 留给"其他" 1 个槽
    # 排序：非"其他"分类按数量**降序**（最多的在前）→ 保留前 non_other_slots 个
    sortable = [(cat, cnt) for cat, cnt in cat_count.items() if cat != "其他"]
    sortable.sort(key=lambda x: -x[1])  # 降序：多的在前
    # 要保留的非"其他"分类 = 前 non_other_slots 个（数量多的优先保留）
    keep = {cat for cat, _ in sortable[:non_other_slots]}
    # 其余全部 → "其他"
    to_merge = {cat for cat, _ in sortable[non_other_slots:]}

    if not to_merge:
        return categorized

    out: List[Dict[str, str]] = []
    for item in categorized:
        if item["category"] in to_merge:
            out.append({**item, "category": "其他"})
        else:
            out.append(item)
    return out


def run_organize_task(
    task_id: str,
    gist_token: str,
    gist_id: str,
    gist_file_name: str,
    api_key: str,
    max_concurrency: int = 5,
    classify_concurrency: int = 3,
):
    """
    任务主流程（在后台线程运行）。
    """
    try:
        tm.set_status(task_id, "running")
        tm.append_log(task_id, f"开始整理任务 (gist_id={gist_id[:8]}...)")
        tm.update_progress(task_id, 0, 100, "读取 Gist", "正在读取 Gist 文件...")

        # ========== 1. 读 Gist ==========
        content, err = get_gist_content(gist_id, gist_file_name, gist_token)
        if err or not content:
            tm.set_error(task_id, f"读取 Gist 失败: {err or '内容为空'}")
            return

        try:
            sync_data = json.loads(content)
        except Exception as e:
            tm.set_error(task_id, f"Gist 文件不是合法 JSON: {e}")
            return

        bookmarks = sync_data.get("bookmarks") or []
        tm.append_log(task_id, f"读取成功，原始书签数（含文件夹）: {sum(_count_nodes(b) for b in bookmarks)}")

        # ========== 2. 收集所有叶子书签 ==========
        leaves = _walk_bookmarks(bookmarks)
        total = len(leaves)
        tm.append_log(task_id, f"共发现 {total} 个书签")
        tm.update_progress(task_id, 0, total, "抓取页面", "准备抓取页面...")

        if total == 0:
            tm.set_error(task_id, "没有书签可以整理")
            return

        # ========== 3. 并发抓取页面 ==========
        results: List[Tuple[Dict, Dict, str]] = []  # (leaf, meta, error)
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_concurrency) as ex:
            future_to_leaf = {ex.submit(fetch_page_meta, leaf["url"]): leaf for leaf in leaves}
            done_count = 0
            for future in concurrent.futures.as_completed(future_to_leaf):
                leaf = future_to_leaf[future]
                meta, err = future.result()
                results.append((leaf, meta, err))
                done_count += 1
                tm.update_progress(
                    task_id, done_count, total, "抓取页面",
                    f"已抓取 {done_count}/{total}: {leaf.get('title', '')[:30]}"
                )

        # 统计抓取成功率
        success = sum(1 for _, _, e in results if e is None)
        tm.append_log(task_id, f"页面抓取完成: 成功 {success}/{total}")

        # ========== 4. 分批 LLM 分类 ==========
        BATCH_SIZE = 15
        classified: List[Dict[str, str]] = []
        batches = [results[i:i + BATCH_SIZE] for i in range(0, len(results), BATCH_SIZE)]
        total_batches = len(batches)
        tm.update_progress(task_id, 0, total_batches, "LLM 分类", f"共 {total_batches} 批待分类")

        for bi, batch in enumerate(batches, 1):
            # 准备入参
            batch_input = []
            for leaf, meta, err in batch:
                batch_input.append({
                    "url": leaf["url"],
                    "title": leaf.get("title", "") or meta.get("title", ""),
                    "domain": meta.get("domain", "") or leaf.get("domain", ""),
                    "description": meta.get("description", ""),
                })
            tm.append_log(task_id, f"分类第 {bi}/{total_batches} 批（{len(batch_input)} 个）")
            tm.update_progress(task_id, bi - 1, total_batches, "LLM 分类", f"正在分类第 {bi}/{total_batches} 批...")

            res = classify_batch(batch_input, api_key)
            # 把原始 title 带回去
            url_to_leaf = {leaf["url"]: leaf for leaf, _, _ in batch}
            for item in res:
                leaf = url_to_leaf.get(item["url"])
                if leaf:
                    classified.append({
                        "url": item["url"],
                        "category": item["category"],
                        "bookmark_title": leaf.get("title", ""),
                    })
            tm.update_progress(task_id, bi, total_batches, "LLM 分类", f"已分类 {bi}/{total_batches} 批")
            # 限流
            if bi < total_batches:
                time.sleep(1.0)

        # ========== 4.5 强制 ≤10 分类（超出则最少项并入"其他"） ==========
        classified = _enforce_category_cap(classified)

        # ========== 5. 生成新 Gist 树 ==========
        tm.update_progress(task_id, total, total, "生成结构", "正在生成分类结构...")
        new_bookmarks = _organize_to_gist_structure(classified, bookmarks)

        # 统计
        org_root = next((b for b in new_bookmarks if b.get("title") == ORGANIZED_ROOT_TITLE), None)
        if not org_root or not org_root.get("children"):
            tm.set_error(task_id, "未能生成分类结构")
            return
        cat_count = len(org_root["children"])
        cat_summary = []
        for folder in org_root["children"]:
            items = folder.get("children", [])
            cat_summary.append({"category": folder["title"], "count": len(items)})

        # ========== 6. 写回 Gist ==========
        tm.update_progress(task_id, total, total, "写回 Gist", "正在写回 Gist...")
        sync_data["bookmarks"] = new_bookmarks
        sync_data["createDate"] = int(time.time() * 1000)
        new_content = json.dumps(sync_data, ensure_ascii=False, indent=None)
        ok, err = update_gist_content(gist_id, gist_file_name, new_content, gist_token,
                                      description=f"AI organized at {time.strftime('%Y-%m-%d %H:%M:%S')}")
        if not ok:
            tm.set_error(task_id, f"写回 Gist 失败: {err}")
            return

        tm.append_log(task_id, f"✅ 整理完成: {total} 个书签 → {cat_count} 个分类")
        tm.update_progress(task_id, total, total, "完成", "整理完成")

        tm.set_result(task_id, {
            "total_bookmarks": total,
            "fetched_ok": success,
            "category_count": cat_count,
            "categories": cat_summary,
            "organized_root": ORGANIZED_ROOT_TITLE,
            "gist_url": f"https://gist.github.com/{gist_id}",
            "completed_at": time.time(),
        })
        tm.set_status(task_id, "success")
    except Exception as e:
        import traceback
        tm.append_log(task_id, f"❌ 异常: {e}\n{traceback.format_exc()}")
        tm.set_error(task_id, f"未捕获异常: {e}")


def _count_nodes(node: Dict) -> int:
    """递归统计节点数"""
    c = 1
    for child in node.get("children") or []:
        c += _count_nodes(child)
    return c
