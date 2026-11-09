"""HTML 与 i18n 一致性校验。

检查项：
1. i18n 属性是否落在标签外（> 后紧跟 data-i18n）
2. 页面用到的 key 是否都在字典里
3. 中英字典是否对称
4. 标签是否闭合（基于栈的粗检）
5. 引用的本地资源是否存在

用法：python check_html.py [文件...]
"""
import os
import re
import sys
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML_FILES = [
    "index.html",
    "product-burner.html",
    "product-calciner.html",
    "product-oilgun.html",
    "product-splashbox.html",
    "about.html",
    "cases.html",
    "contact.html",
    "business.html",
    "news.html",
    "legal.html",
    "sitemap.html",
]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}


def load_dict():
    """从 i18n.js 中提取中英字典。"""
    src = open(os.path.join(ROOT, "assets/js/i18n.js"), encoding="utf-8").read()
    zh_blk = src[src.index("zh: {"):src.index("en: {")]
    en_blk = src[src.index("en: {"):]
    pat = r'"([\w.]+)":\s*"((?:[^"\\]|\\.)*)"'
    return (
        dict(re.findall(pat, zh_blk)),
        dict(re.findall(pat, en_blk)),
    )


def check_attr_outside_tag(files):
    """属性被插到标签外面：> 之后紧跟 data-i18n。"""
    bad = []
    for f in files:
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            continue
        for i, line in enumerate(open(p, encoding="utf-8"), 1):
            if re.search(r">\s*data-i18n", line):
                bad.append(f"{f}:{i}  {line.strip()[:90]}")
    return bad


def check_keys(files, zh, en):
    used = {}
    for f in files:
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            continue
        s = open(p, encoding="utf-8").read()
        for k in re.findall(r'data-i18n(?:-html|-placeholder)?="([^"]+)"', s):
            used.setdefault(k, []).append(f)
    missing_zh = sorted(k for k in used if k not in zh)
    missing_en = sorted(k for k in used if k not in en)
    return used, missing_zh, missing_en


def check_dict_symmetry(zh, en):
    only_zh = sorted(set(zh) - set(en))
    only_en = sorted(set(en) - set(zh))
    return only_zh, only_en


def check_tags(files):
    """粗略检查标签闭合。"""
    problems = []
    for f in files:
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            continue
        s = open(p, encoding="utf-8").read()
        s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
        s = re.sub(r"<script\b.*?</script>", "", s, flags=re.S | re.I)
        s = re.sub(r"<style\b.*?</style>", "", s, flags=re.S | re.I)
        stack = []
        for m in re.finditer(r"<(/?)([a-zA-Z][\w-]*)([^>]*?)(/?)>", s):
            closing, tag, attrs, selfclose = m.groups()
            tag = tag.lower()
            if tag in VOID or selfclose:
                continue
            if closing:
                if not stack:
                    problems.append(f"{f}: 多余的 </{tag}>")
                elif stack[-1][0] != tag:
                    problems.append(
                        f"{f}: </{tag}> 与 <{stack[-1][0]}> 不匹配（行 {s[:m.start()].count(chr(10))+1}）"
                    )
                    stack.pop()
                else:
                    stack.pop()
            else:
                stack.append((tag, m.start()))
        if stack:
            problems.append(f"{f}: 未闭合标签 {[t for t, _ in stack][:5]}")
    return problems


def check_assets(files):
    """检查本地资源引用是否存在。"""
    missing = []
    for f in files:
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            continue
        s = open(p, encoding="utf-8").read()
        for m in re.findall(r'(?:src|href)="([^"#:]+?)"', s):
            if m.startswith(("http", "mailto", "tel", "//", "data:")):
                continue
            # 去掉查询串与版本号
            path = m.split("?")[0].lstrip("/")
            if not path:
                continue
            if not os.path.exists(os.path.join(ROOT, path)):
                missing.append(f"{f}: {m}")
    return sorted(set(missing))


def main():
    files = sys.argv[1:] or HTML_FILES
    files = [f for f in files if os.path.exists(os.path.join(ROOT, f))]

    zh, en = load_dict()
    ok = True

    print("=== 1. i18n 属性位置 ===")
    bad = check_attr_outside_tag(files)
    if bad:
        ok = False
        for b in bad:
            print(f"  ❌ {b}")
    else:
        print("  ✅ 无属性落在标签外")

    print("\n=== 2. 字典键完整性 ===")
    used, miss_zh, miss_en = check_keys(files, zh, en)
    print(f"  页面共使用 {len(used)} 个 key")
    if miss_zh:
        ok = False
        print(f"  ❌ 中文字典缺失: {miss_zh}")
    if miss_en:
        ok = False
        print(f"  ❌ 英文字典缺失: {miss_en}")
    if not miss_zh and not miss_en:
        print("  ✅ 所有 key 在中英字典中均存在")

    print("\n=== 3. 中英字典对称性 ===")
    only_zh, only_en = check_dict_symmetry(zh, en)
    print(f"  中文 {len(zh)} 键 / 英文 {len(en)} 键")
    if only_zh or only_en:
        ok = False
        if only_zh:
            print(f"  ❌ 仅中文有: {only_zh}")
        if only_en:
            print(f"  ❌ 仅英文有: {only_en}")
    else:
        print("  ✅ 完全对称")

    print("\n=== 4. 标签闭合 ===")
    tags = check_tags(files)
    if tags:
        ok = False
        for t in tags[:10]:
            print(f"  ❌ {t}")
    else:
        print("  ✅ 标签闭合正常")

    print("\n=== 5. 本地资源引用 ===")
    assets = check_assets(files)
    if assets:
        ok = False
        for a in assets:
            print(f"  ❌ {a}")
    else:
        print("  ✅ 全部存在")

    print("\n" + ("✅ 全部检查通过" if ok else "❌ 存在问题，见上方"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
