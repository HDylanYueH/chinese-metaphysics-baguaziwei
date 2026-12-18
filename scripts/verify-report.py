#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify-report.py — 报告终检(规范 + 数据回勾)

把此前每轮临时写的检查固化下来:HTML 硬性规范、MD/HTML 与底稿的三方一致性、图例与可访问性。
设计原则:只比对「日期+星期+干支+十神」四元组,不要求整行字面相同(各产物表达方式不同)。

用法:
  python3 verify-report.py --html <报告.html> --md <报告.md> [--base <计算底稿.md>]
退出码:0 全过;1 有失败项(逐项打印)
"""
import argparse, os, re, sys
from html.parser import HTMLParser

VOID = {"meta", "br", "img", "input", "hr", "link", "circle", "rect", "polyline",
        "line", "path", "col", "source", "area"}
ALLOWED_SYMBOLS = set("✓⚠★⏱×")          # 白名单:其余 emoji/符号区字符视为违规
BAD_EMOJI = r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F]"
REQUIRED = ["<!DOCTYPE html>", 'charset="utf-8"', 'name="viewport"', "<title>",
            "<main", 'lang="zh-CN"', "免责声明", "tool-verified"]
GZ = r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]"
DAY = r"[一二三四五六日]"


def dpat_of(full, short):
    """报告日期列可能照抄底稿的全日期,也可能写短日期,两种都接受"""
    return rf"(?:{full}|{short})"


def row_hit(m, h, full, short, wk, gz, ss):
    """该四元组(日期/星期/干支/十神)是否同时出现在 MD 与 HTML"""
    d = dpat_of(full, short)
    return (bool(re.search(rf"\|\s*{d}\s*\|\s*{wk}\s*\|\s*{gz}\s*\|\s*{ss}\s*\|", m)),
            bool(re.search(rf"<td>{d}</td><td>{wk}</td><td>{gz}</td><td>{ss}</td>", h)))


def lunar_hit(m, h, full, short, val):
    """该日所在行是否存在且含农历值 val"""
    d = dpat_of(full, short)
    hrow = re.search(rf"<td>{d}</td>.*?</tr>", h, re.S)
    mdline = next((l for l in m.splitlines() if re.match(rf"^\|\s*{d}\s*\|", l)), "")
    return bool(hrow and val in hrow.group(0)), val in mdline


class TagBalance(HTMLParser):
    """标签配对检查(用于确认 HTML 解析无结构性错误)"""
    def __init__(self):
        super().__init__(); self.stack = []; self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(self.stack.pop())
            if self.stack:
                self.stack.pop()
        else:
            self.errors.append(f"stray </{tag}>")


def selftest():
    """回勾匹配自检(防回归):日期列全/短两种写法都命中,篡改干支或农历必须失配。
    用法:python3 verify-report.py --selftest"""
    F, S, WK, GZ, SS = "2026-09-21", "09-21", "一", "戊戌", "食神"

    def md(d, gz=GZ, ln="八月十一"):
        return f"| 日期 | 星期 | 干支 | 十神 | 农历 |\n|---|---|---|---|---|\n| {d} | {WK} | {gz} | {SS} | {ln} |\n"

    def html(d, gz=GZ, ln="八月十一"):
        return f"<table><tr><td>{d}</td><td>{WK}</td><td>{gz}</td><td>{SS}</td><td>{ln}</td></tr></table>"

    cases = [
        ("全日期命中", row_hit(md(F), html(F), F, S, WK, GZ, SS), (True, True)),
        ("短日期命中", row_hit(md(S), html(S), F, S, WK, GZ, SS), (True, True)),
        ("异格式日期不命中", row_hit(md("09/21"), html("09/21"), F, S, WK, GZ, SS), (False, False)),
        ("干支篡改不命中", row_hit(md(F, gz="己戌"), html(F, gz="己戌"), F, S, WK, GZ, SS), (False, False)),
        ("农历命中", lunar_hit(md(F), html(F), F, S, "八月十一"), (True, True)),
        ("农历篡改不命中", lunar_hit(md(F, ln="腊月初一"), html(F, ln="腊月初一"), F, S, "八月十一"), (False, False)),
    ]
    for i, (name, got, want) in enumerate(cases, 1):
        if got != want:
            print(f"FAIL #{i} {name}: got {got}, want {want}"); return 1
    print(f"selftest OK ({len(cases)} cases)")
    return 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True)
    ap.add_argument("--md", required=True)
    ap.add_argument("--base", help="计算底稿(可选):给出后做三方数据回勾")
    a = ap.parse_args()
    h = open(a.html, encoding="utf-8").read()
    m = open(a.md, encoding="utf-8").read()
    fails = []

    def chk(name, ok, detail=""):
        print(f"{name}: {'PASS' if ok else 'FAIL ' + str(detail)}")
        if not ok:
            fails.append(name)

    # 规范层
    chk("C1 零 em/en dash", (h.count("—") + h.count("–") + m.count("—") + m.count("–")) == 0)
    bad_sym = [c for c in re.findall(BAD_EMOJI, h) if c not in ALLOWED_SYMBOLS]
    chk("C2 符号白名单", not bad_sym, bad_sym[:5])
    chk("C3 字号阶梯(禁 11/13/15px)", not re.findall(r"font-size:\s*(11|13|15)px", h))
    chk("C4 必需标签", all(x in h for x in REQUIRED),
        [x for x in REQUIRED if x not in h])
    chk("C5 无外链资源", not re.findall(r'(?:src|href)="https?://[^"]+"', h))
    chk("C6 SVG 无 var() 属性", not re.findall(r'="var\(', h))
    p = TagBalance(); p.feed(h)
    chk("C7 HTML 标签配对", not p.errors and not p.stack, (p.errors[:3], p.stack[:3]))
    if "<svg" in h:
        chk("C8 图形可访问性", all(x in h for x in ['role="img"', "aria-label", "<title>", "<desc>"]),
            "缺 role/aria-label/title/desc")
        chk("C9 图例双层(图内+图下)",
            h.count("机遇信号条数") >= 2 and h.count("阻力信号条数") >= 2,
            f"机遇 {h.count('机遇信号条数')} 次 / 阻力 {h.count('阻力信号条数')} 次(各需 >= 2)")
        # C12 图形数据点 == 表格行数(数据点必落在网格线上;图例标记不落在网格线上)
        rows_n = len(re.findall(r"<td>\d\d-\d\d</td>|<td>\d{4}-\d\d-\d\d</td>", h))
        grid_ys = {int(y) for y in re.findall(r'<line[^>]*y1="(\d+)"', h)}
        pts = [(int(a), int(b)) for a, b in re.findall(r'<(?:circle|rect)[^>]*?(?:cx|x)="(\d+)"[^>]*?(?:cy|y)="(\d+)"', h)]
        # 圆点落在网格线上,方块为 8x8 居中写作 y-4;图例标记两者都不满足
        data_pts = [p for p in pts if p[1] in grid_ys or (p[1] + 4) in grid_ys]
        chk("C12 图形数据点 == 表格行数", rows_n > 0 and len(data_pts) == rows_n * 2,
            f"表格 {rows_n} 行,数据点 {len(data_pts)}(应为 {rows_n * 2};网格线 y={sorted(grid_ys)})")

    # 数据层:底稿四元组必须同时出现在 MD 与 HTML(仅适用于日粒度底稿;逐年表底稿跳过)
    if a.base:
        base = open(a.base, encoding="utf-8").read()
        rows = re.findall(rf"\|\s*(\d{{4}}-(\d\d-\d\d))\s*\|\s*({DAY})\s*\|\s*({GZ})\s*\|\s*([^\s|]+)\s*\|\s*([^|]+?)\s*\|", base)
        if not rows:
            print("C10-C11 逐行回勾: SKIP(该底稿非日粒度格式,如逐年表)")
        else:
            chk("C10 底稿含逐行数据", len(rows) > 0, len(rows))
            miss = []
            for full, short, wk, gz, ss, _ln in rows:
                inmd, inhtml = row_hit(m, h, full, short, wk, gz, ss)
                if not (inmd and inhtml):
                    miss.append((short, gz, ss, inmd, inhtml))
            chk(f"C11 逐行 底稿=MD=HTML({len(rows)} 行)", not miss, miss[:3])
            # C13 农历列回勾(硬要求):逐日农历必须与底稿一致,且落在该日所在行内
            # 底稿农历单元格形如「丙午年八月廿四」,去掉干支年前缀即为报告中的农历值
            lmiss = []
            for full, short, wk, gz, ss, ln_cell in rows:
                val = re.sub(r"^.*?年", "", ln_cell).strip()
                if not val:
                    lmiss.append((short, "底稿农历无法解析", ln_cell)); continue
                okh, okm = lunar_hit(m, h, full, short, val)
                if not (okh and okm):
                    lmiss.append((short, val, okh, okm))
            chk(f"C13 农历列回勾({len(rows)} 日)", not lmiss, lmiss[:3])

    print()
    print("FAILED: " + ", ".join(fails) if fails else "ALL PASS")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
