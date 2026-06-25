#!/usr/bin/env python3
"""
单元测试：_clean_category 和 _sanitize_category
验证清理逻辑正确（不再硬性归一化到 10 大类）
"""
import sys
sys.path.insert(0, "/root/bookmarkhub-ai-organizer")
from llm_classify import _clean_category, _sanitize_category

tests = [
    # (input, expected, description)
    # ===== 基本清理 =====
    ("加密货币", "加密货币", "保留简单中文"),
    ("AI 工具", "AI 工具", "保留带空格的简单分类"),
    ("  加密货币  ", "加密货币", "去首尾空白"),
    ('"加密货币"', "加密货币", "去首尾双引号"),
    ("'AI 工具'", "AI 工具", "去首尾单引号"),
    ("`编程开发`", "编程开发", "去反引号"),

    # ===== 括号注释清理 =====
    ("金融理财(加密货币)", "金融理财", "去半角括号注释"),
    ("金融理财（加密货币）", "金融理财", "去全角括号注释"),
    ("编程开发 (前端)", "编程开发", "去带空格的半角括号"),
    ("工具(临时邮箱)", "工具", "去半角括号"),

    # ===== 分隔符清理 =====
    ("编程/开发", "编程 开发", "斜杠转空格"),
    ("编程|开发", "编程 开发", "竖线转空格"),

    # ===== 限长 =====
    ("很长的分类名字符数超过十二字", "很长的分类名字符数超过十", "截断超过 12 字"),

    # ===== 空值兜底 =====
    ("", "其他", "空字符串"),
    (None, "其他", "None"),
    ("   ", "其他", "只有空白"),

    # ===== LLM 自由命名测试（这是核心） =====
    # 这些之前会被归一化到 10 大类，现在保留原样
    ("加密货币", "加密货币", "✅ LLM 自由命名 1"),
    ("区块链", "区块链", "✅ LLM 自由命名 2"),
    ("AI 绘画", "AI 绘画", "✅ LLM 自由命名 3"),
    ("AI 编程", "AI 编程", "✅ LLM 自由命名 4"),
    ("AI 写作", "AI 写作", "✅ LLM 自由命名 5"),
    ("效率工具", "效率工具", "✅ LLM 自由命名 6"),
    ("学习资源", "学习资源", "✅ LLM 自由命名 7"),
    ("视频娱乐", "视频娱乐", "✅ LLM 自由命名 8"),
    ("博客", "博客", "✅ LLM 自由命名 9"),
    ("电商", "电商", "✅ LLM 自由命名 10"),
    ("生活工具", "生活工具", "✅ LLM 自由命名 11"),
]

passed = 0
failed = 0
for inp, expected, desc in tests:
    got_clean = _clean_category(inp)
    got_sanitize = _sanitize_category(inp)
    if got_clean == expected and got_sanitize == expected:
        passed += 1
        print(f"  ✅ {desc}: _clean({inp!r}) = {got_clean!r}")
    else:
        failed += 1
        print(f"  ❌ {desc}:")
        print(f"     input:      {inp!r}")
        print(f"     expected:   {expected!r}")
        print(f"     _clean:     {got_clean!r}")
        print(f"     _sanitize:  {got_sanitize!r}")

print(f"\n{'='*60}")
print(f"📊 单元测试结果: {passed}/{passed+failed} 通过 ({passed/(passed+failed)*100:.1f}%)")
print(f"{'='*60}")

if failed == 0:
    print("🎉 全部通过！新规则下清理逻辑正确")
    sys.exit(0)
else:
    print("⚠️ 有失败用例，请检查")
    sys.exit(1)