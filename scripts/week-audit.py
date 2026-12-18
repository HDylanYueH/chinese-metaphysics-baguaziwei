#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
week-audit.py — 周报「计算底稿」生成器(日粒度,客观计算层)

与 chart-audit.py 同一纪律:所有关系查基准表、农历与干支由黄历引擎核验、不凭印象。
复用 chart-audit.py 的关系表与十神规则(import 加载,不重复实现)。

用法:
  python3 week-audit.py --start 2026-09-21 --days 7 --solar <出生日期> --time <HH:MM> \
      --gender <性别> --place <出生地> --dayun <当前大运干支>

输出:Markdown 底稿(逐日干支/十神/农历/关系/喜忌/机遇阻力信号)+ 每周小结
"""
import argparse, json, os, subprocess, sys, importlib.util
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))

# 复用 chart-audit.py 的基准表与函数(单一来源,避免两套表漂移)
_spec = importlib.util.spec_from_file_location("chart_audit", os.path.join(HERE, "chart-audit.py"))
ca = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ca)
rel, shishen, SIHUA, ZHI_WX, GAN_WX = ca.rel, ca.shishen, ca.SIHUA, ca.ZHI_WX, ca.GAN_WX

XIYONG = {"水", "木"}   # 身强喜泄喜财 + 调候壬甲
JISHEN = {"土", "金"}


def lunar_of(date_str: str) -> dict:
    """调用引擎 B 取黄历(干支 + 农历),独立核验"""
    r = subprocess.run(["node", "bazi-mcp-chart.mjs", "--calendar", date_str],
                       cwd=HERE, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(f"[黄历引擎失败] {date_str}: {r.stderr[:200]}\n")
        return {}
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True, help="周起始日 YYYY-MM-DD(周一)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--solar", required=True, help="命主出生日期")
    ap.add_argument("--time", default="12:00")
    ap.add_argument("--gender", default="男")
    ap.add_argument("--place", default="北京")
    ap.add_argument("--dayun", help="当前大运干支(如 乙巳);不填则自动从引擎取")
    args = ap.parse_args()

    # 命局(三引擎之一:引擎 A 取四柱与大运)
    a = json.loads(subprocess.run(["node", "bazi-chart.js", args.solar, *args.time.split(":"), args.gender, "--json"],
                                  cwd=HERE, capture_output=True, text=True).stdout)
    sz = a["bazi"]["siZhu"]
    me = sz["day"]["gan"]
    pillars = {"年": sz["year"]["zhi"], "月": sz["month"]["zhi"], "日": sz["day"]["zhi"], "时": sz["hour"]["zhi"]}
    # 当前大运
    dy = args.dayun
    if not dy:
        y0 = int(datetime.now().year)
        for d in a["bazi"]["dayun"]:
            if d["startYear"] <= y0 <= d["endYear"]:
                dy = d["ganZhi"]["gan"] + d["ganZhi"]["zhi"]; break
    dy_zhi = dy[-1] if dy else ""

    start = datetime.strptime(args.start, "%Y-%m-%d")
    L = ["# 周报计算底稿(week-audit.py 生成,客观计算层)", "",
         f"- 命局:{''.join(sz[p]['gan'] + sz[p]['zhi'] for p in ['year','month','day','hour'])} · 日主 {me} · 当前大运 {dy}",
         f"- 区间:{start:%Y-%m-%d} 起 {args.days} 天",
         f"- 喜用:{'/'.join(sorted(XIYONG))} · 忌神:{'/'.join(sorted(JISHEN))}(口径见 SKILL.md 纪律 2)", ""]
    L += ["| 日期 | 星期 | 干支 | 太岁十神 | 农历(引擎核验) | 节气 | 与命局/大运/流年关系 | 五行 | 伏吟 | 机遇信号 | 阻力信号 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]

    wk = []
    ln_gz = ""   # 流年干支(太岁),取自黄历引擎
    for i in range(args.days):
        d = start + timedelta(days=i)
        ds = f"{d:%Y-%m-%d}"
        cal = lunar_of(ds)
        _gz = cal.get("干支", "").split()
        if not ln_gz:
            ln_gz = _gz[0] if _gz else ""
        mon_gz = _gz[1] if len(_gz) > 1 else ""   # 流月月建(逐日取,跨月时会变)
        gz = (cal.get("干支", "").split() or ["", "", ""])
        day_gz = gz[2] if len(gz) >= 3 else ""
        g, z = (day_gz[0], day_gz[1]) if len(day_gz) == 2 else ("", "")
        lunar = cal.get("农历", "").replace("农历", "").strip()
        jieqi = cal.get("节气", "")
        week = "一二三四五六日"[d.weekday()]

        rels, luck, risk, fuyin = [], [], [], []
        for pname, pz in pillars.items():
            r = rel(z, pz)
            if r != "无":
                rels.append(f"{pname}柱{r}")
                (luck if ("六合" in r or "半合" in r) else risk).append(f"与{pname}柱{r}")
            if z == pz:
                fuyin.append(f"{pname}柱")
        if dy_zhi:
            r = rel(z, dy_zhi)
            if r != "无":
                rels.append(f"大运{r}")
                (luck if ("六合" in r or "半合" in r) else risk).append(f"与大运{r}")
            if z == dy_zhi:
                fuyin.append("大运")
        # 流年(太岁)层:同柱为太岁伏吟,冲合破害刑同样计入
        if ln_gz:
            lnz = ln_gz[-1]
            if z == lnz and g == ln_gz[0]:
                rels.append("流年伏吟(同柱)")
                fuyin.append("流年")
                risk.append("与流年同柱(太岁伏吟)")
            else:
                r = rel(z, lnz)
                if r != "无":
                    rels.append(f"流年{r}")
                    (luck if ("六合" in r or "半合" in r) else risk).append(f"与流年{r}")
        # 流月(月建)层:日柱与当月月建同柱为月建伏吟
        if mon_gz:
            mz = mon_gz[-1]
            if z == mz and g == mon_gz[0]:
                rels.append("月建伏吟(同柱)")
                fuyin.append("月建")
                risk.append("与月建同柱(月建伏吟)")
            else:
                r = rel(z, mz)
                if r != "无":
                    rels.append(f"月建{r}")
                    (luck if ("六合" in r or "半合" in r) else risk).append(f"与月建{r}")
        # 五行喜忌(以地支为主,天干附注)
        wxs = f"干{GAN_WX.get(g, '')} · 支{ZHI_WX.get(z, '')}"
        if ZHI_WX.get(z) in XIYONG: luck.append(f"地支{z}属喜用")
        if ZHI_WX.get(z) in JISHEN: risk.append(f"地支{z}属忌神")
        ss = shishen(me, g) if g else ""
        row = (ds, week, day_gz, ss, lunar, jieqi or "无", "; ".join(rels) or "无", wxs,
               "+".join(fuyin) or "无", "; ".join(luck) or "无", "; ".join(risk) or "无")
        wk.append(row)
        L.append("| " + " | ".join(row) + " |")
    L.append("")
    # 小结:信号条数(仅供浏览,条数多不等于吉凶强弱)
    L += ["## 信号条数一览(结构条数,非吉凶强度)", "", "| 日期 | 机遇信号条数 | 阻力信号条数 |", "|---|---|---|"]
    for r in wk:
        L.append(f"| {r[0]} | {0 if r[9] == '无' else len(r[9].split('; '))} | {0 if r[10] == '无' else len(r[10].split('; '))} |")
    L.append("")
    # 节气:从区间内每日黄历数据汇总(不硬编码)
    jq = {}
    for r in wk:
        if r[5] != "无":
            jq.setdefault(r[5], r[0])
    L += ["## 区间内节气(黄历引擎输出)", "", "| 节气 | 落在 |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in jq.items()] or ["| 无 | 无 |"]
    L.append("")
    out = "\n".join(L)
    if not out.endswith("\n"):
        out += "\n"          # 统一末尾换行:stdout 与落盘文件逐字节一致(便于归档校验)
    p = f"/tmp/week-audit-{args.start}.md"
    open(p, "w", encoding="utf-8").write(out)
    sys.stdout.write(out)
    sys.stderr.write(f"\n[底稿已写入] {p}\n")


if __name__ == "__main__":
    main()
