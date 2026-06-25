#!/usr/bin/env python3
"""
单元测试：_enforce_category_cap 修复后行为
- 应该保留数量**多**的分类，合并数量**少**的到"其他"
- 之前有 bug：sort 升序后取前 N 个 → 实际保留的是最少 N 个
"""
import sys
sys.path.insert(0, '/root/bookmarkhub-ai-organizer')
from organizer import _enforce_category_cap

tests = [
    # (input, expected_categories_after, description)
    # ===== 不触发 cap（≤10） =====
    (
        [{"url": f"u{i}", "category": c} for i, c in enumerate(
            ["加密货币"]*5 + ["AI 工具"]*3 + ["编程开发"]*2
        )],
        {"加密货币", "AI 工具", "编程开发"},
        "≤10 类不触发 cap",
    ),

    # ===== 触发 cap（11 类）=====
    # 加密货币 6 / AI 工具 4 / 视频娱乐 4 / 在线工具 4 / 编程开发 3 / 社交媒体 3
    # 生活服务 2 / 学习教育 1 / 购物消费 1 / 新闻资讯 1 / 其他 1
    # 11 类（10 非其他 + 1 其他），非其他保留 9，合并最少 1 个到"其他"
    # 期望：保留 加密货币(6)/AI工具(4)/视频娱乐(4)/在线工具(4)/编程开发(3)/社交媒体(3)/生活服务(2)/学习教育(1)/购物消费(1)
    # 合并：新闻资讯(1) → "其他"
    (
        [{"url": f"u{i}", "category": c} for i, c in enumerate(
            ["加密货币"]*6 + ["AI 工具"]*4 + ["视频娱乐"]*4 + ["在线工具"]*4 +
            ["编程开发"]*3 + ["社交媒体"]*3 + ["生活服务"]*2 +
            ["学习教育"] + ["购物消费"] + ["新闻资讯"] + ["其他"]
        )],
        {"加密货币", "AI 工具", "视频娱乐", "在线工具", "编程开发", "社交媒体", "生活服务", "学习教育", "购物消费", "其他"},
        "11 类 → cap 后 10 类（保留多的，合并少的）",
    ),

    # ===== 12 类（极端情况）=====
    # 非其他 11 个，要保留 9 个，合并 2 个最少
    (
        [{"url": f"u{i}", "category": c} for i, c in enumerate(
            ["加密货币"]*10 + ["AI 工具"]*5 + ["编程开发"]*3 +
            ["学习教育"]*2 + ["购物消费"] + ["新闻资讯"] +
            ["生活服务"] + ["视频娱乐"] + ["在线工具"] + ["社交媒体"] + ["娱乐"] + ["其他"]
        )],
        {"加密货币", "AI 工具", "编程开发", "学习教育", "购物消费", "新闻资讯", "生活服务", "视频娱乐", "在线工具", "其他"},
        "12 类 → cap 后 10 类（合并最少的购物消费/新闻资讯/娱乐/社交媒体 中的若干）",
    ),
]

passed = 0
failed = 0
for inp, expected, desc in tests:
    out = _enforce_category_cap(inp)
    got_cats = set(item["category"] for item in out)
    if got_cats == expected:
        passed += 1
        print(f"  ✅ {desc}")
        print(f"     保留: {sorted(got_cats)}")
    else:
        failed += 1
        print(f"  ❌ {desc}")
        print(f"     期望: {sorted(expected)}")
        print(f"     实际: {sorted(got_cats)}")
        # 显示哪些被合并了
        merged = set(item["category"] for item in inp) - got_cats
        print(f"     合并到'其他': {merged}")

print(f"\n{'='*60}")
print(f"📊 _enforce_category_cap 测试: {passed}/{passed+failed} 通过")
print(f"{'='*60}")

if failed == 0:
    print("🎉 cap 修复正确！保留多的，合并少的")
    sys.exit(0)
else:
    print("⚠️ 还有问题")
    sys.exit(1)