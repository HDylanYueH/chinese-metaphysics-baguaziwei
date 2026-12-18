#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chart-audit.py — 命理报告「计算底稿」生成器(客观计算层)

设计原则(对应 SKILL.md 纪律 1-5):
  1. 只使用本次运行的三引擎输出 + 本文件内硬编码基准表(来自 references/ 知识库)
  2. 力量核对必做(官杀制化 / 比劫vs财 / 印vs食伤)
  3. 地支关系一律查基准表,禁止凭印象
  4. 逐年输出「机遇信号 / 阻力信号」双栏
  5. 输出可复核的底稿,报告文字必须由底稿生成

用法:
  python3 chart-audit.py --solar 1990-1-1 --time 14:30 --gender 男 --from 2026 --to 2036
  可选 --json-out <path> 输出结构化 JSON

依赖:同目录下 bazi-chart.js / bazi-mcp-chart.mjs / ziwei-chart.js(node 可运行)
"""
import argparse, json, re, subprocess, sys, os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))

# ══════════════ 基准表(来源:references/ 知识库 + 传统标准) ══════════════
GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GAN_WX = dict(zip(GAN, "木木火火土土金金水水"))
# 阴阳:甲丙戊庚壬=阳;乙丁己辛癸=阴(自审查修正:原表错位,曾导致天干十神全反)
GAN_YY = dict(zip(GAN, "阳阴阳阴阳阴阳阴阳阴"))
ZHI_WX = dict(zip(ZHI, "水土木木土火火土金金土水"))
# 地支藏干(本气, 中气, 余气)
CANG = {"子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"], "卯": ["乙"],
        "辰": ["戊", "乙", "癸"], "巳": ["丙", "庚", "戊"], "午": ["丁", "己"],
        "未": ["己", "丁", "乙"], "申": ["庚", "壬", "戊"], "酉": ["辛"],
        "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"]}
CANG_W = [1.0, 0.5, 0.3]  # 本气/中气/余气权重

# 六冲 / 六合 / 六破 / 六害(无序对)
def _pairs(s):
    out = set()
    for seg in s.split("·"):
        out.add(tuple(seg)); out.add((seg[1], seg[0]))
    return out
CHONG = _pairs("子午·丑未·寅申·卯酉·辰戌·巳亥")
HE    = _pairs("子丑·寅亥·卯戌·辰酉·巳申·午未")
PO    = _pairs("子酉·卯午·寅亥·辰丑·未戌·巳申")   # 注意:午与酉之间无破
HAI   = _pairs("子未·丑午·寅巳·卯辰·申亥·酉戌")
SANXING = [("寅", "巳", "申"), ("丑", "戌", "未")]  # 三刑组
ZIXING = "辰午酉亥"                                  # 自刑
LIUHE_XING = ("子", "卯")                            # 无礼之刑

# 天干五合 / 天干相冲
GAN_HE = _pairs("甲己·乙庚·丙辛·丁壬·戊癸")
GAN_CHONG = _pairs("甲庚·乙辛·丙壬·丁癸")

def grel(g1: str, g2: str) -> str:
    """两个天干的关系:五合 / 相冲 / 伏吟"""
    if g1 == g2: return "伏吟"
    if (g1, g2) in GAN_HE: return "天干合"
    if (g1, g2) in GAN_CHONG: return "天干冲"
    return "无"

# 十天干四化(references/四化规则.md 原文照录)
SIHUA = {
    "甲": ("廉贞", "破军", "武曲", "太阳"), "乙": ("天机", "天梁", "紫微", "太阴"),
    "丙": ("天同", "天机", "文昌", "廉贞"), "丁": ("太阴", "天同", "天机", "巨门"),
    "戊": ("贪狼", "太阴", "右弼", "天机"), "己": ("武曲", "贪狼", "天梁", "文曲"),
    "庚": ("太阳", "武曲", "太阴", "天同"), "辛": ("巨门", "太阳", "文曲", "文昌"),
    "壬": ("天梁", "紫微", "左辅", "武曲"), "癸": ("破军", "巨门", "太阴", "贪狼"),
}

def shishen(me: str, other: str) -> str:
    """十神:同/异 + 生克。me=日主天干。"""
    sheng = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    mw, ow = GAN_WX[me], GAN_WX[other]
    same = GAN_YY[me] == GAN_YY[other]
    if mw == ow: return "比肩" if same else "劫财"
    if sheng[mw] == ow: return "食神" if same else "伤官"
    if ke[mw] == ow: return "偏财" if same else "正财"
    if ke[ow] == mw: return "七杀" if same else "正官"
    if sheng[ow] == mw: return "偏印" if same else "正印"
    raise ValueError("unreachable")

def ganzhi_of(year: int) -> str:
    """公历年 → 年柱干支(以立春为界,此处只用于年序,精确月/日柱由引擎给出)"""
    i = (year - 4) % 60
    return GAN[i % 10] + ZHI[i % 12]

def rel(a: str, b: str) -> str:
    """两个地支的关系(查基准表);含三合半合"""
    out = []
    if (a, b) in CHONG: out.append("六冲")
    if (a, b) in HE: out.append("六合")
    if (a, b) in PO: out.append("六破")
    if (a, b) in HAI: out.append("六害")
    for grp in SANXING:
        if a in grp and b in grp and a != b: out.append("三刑")
    if a == b and a in ZIXING: out.append("自刑")
    if a == b: out.append("伏吟")
    if {a, b} == set(LIUHE_XING): out.append("相刑")
    # 三合半合(任两支同组)
    for trio, wx in [("申子辰", "水"), ("亥卯未", "木"), ("寅午戌", "火"), ("巳酉丑", "金")]:
        if a in trio and b in trio and a != b:
            out.append(f"半合{wx}局")
    return "+".join(out) if out else "无"

def run(cmd, cwd=HERE) -> str:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(f"[engine fail] {' '.join(cmd)}\n{r.stderr[:500]}\n")
        sys.exit(1)
    return r.stdout

# ══════════════ 引擎调用 ══════════════
def load_engines(solar: str, hh: int, mm: int, gender: str, place: str = "北京"):
    a = json.loads(run(["node", "bazi-chart.js", solar, str(hh), str(mm), gender, "--json"]))
    b = json.loads(run(["node", "bazi-mcp-chart.mjs", f"{solar}", str(hh), str(mm), gender, "--compact"]))
    zw_raw = run(["node", "ziwei-chart.js", solar, str(hh), str(0), gender, place])
    return a, b, zw_raw

def parse_ziwei_table(zw_raw: str):
    """从 ziwei-chart.js 文本解析完整宫位表(含亮度/四化/全部辅星/大限)"""
    out = {}
    order = []
    for line in zw_raw.splitlines():
        m = re.match(r"\|\s*([\u4e00-\u9fa5()]+?)\s*\|\s*([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])\s*\|\s*([^|]*)\|\s*([^|]*)\|\s*([^|]*)\|", line)
        if not m or m.group(1) in ("宫位",):
            continue
        gong = m.group(1).strip().replace("(身)", "")  # 宫名归一化:iztro 文本表带 "(身)" 后缀,不剥掉会导致 focus 匹配失败
        out[gong] = {"gan": m.group(2), "zhi": m.group(3),
                     "stars": m.group(4).strip(), "aux": m.group(5).strip(), "daxian": m.group(6).strip()}
        order.append(gong)
    return out, order

# ══════════════ 八字核对 ══════════════
def bazi_section(a, b):
    bazi = a["bazi"]
    sz = bazi["siZhu"]
    me = sz["day"]["gan"]
    pillars = {"年": (sz["year"]["gan"], sz["year"]["zhi"]),
               "月": (sz["month"]["gan"], sz["month"]["zhi"]),
               "日": (sz["day"]["gan"], sz["day"]["zhi"]),
               "时": (sz["hour"]["gan"], sz["hour"]["zhi"])}
    L = []
    L.append("## 一、四柱与十神(引擎输出 + 脚本复核)")
    L.append("")
    L.append("| 柱 | 干支 | 天干十神 | 藏干 | 藏干十神 |")
    L.append("|---|---|---|---|---|")
    for pos, (g, z) in pillars.items():
        cg = CANG[z]
        cg_ss = "、".join(f"{c}({shishen(me, c)})" for c in cg)
        gs = "日主" if pos == "日" else shishen(me, g)
        L.append(f"| {pos}柱 | {g}{z} | {gs} | {'·'.join(cg)} | {cg_ss} |")
    L.append("")
    L.append(f"- 日主:**{me}**(引擎 A 标注:{bazi['dayMaster'].get('element', '') if isinstance(bazi.get('dayMaster'), dict) else ''})")
    L.append(f"- 三引擎四柱互证:A=`{''.join(pillars[p][0] + pillars[p][1] for p in ['年','月','日','时'])}` / B=`{b['八字'].replace(' ', '')}` → {'一致 ✓' if ''.join(pillars[p][0]+pillars[p][1] for p in ['年','月','日','时']) == b['八字'].replace(' ','') else '不一致 ✗'}")

    # ── 力量计算(脚本独立计算,与引擎对照)──
    surface = {k: 0 for k in "木火土金水"}
    weighted = {k: 0.0 for k in "木火土金水"}
    for pos, (g, z) in pillars.items():
        surface[GAN_WX[g]] += 1
        weighted[GAN_WX[g]] += 1.0
        for i, c in enumerate(CANG[z]):
            if i == 0:
                surface[ZHI_WX[z]] += 1
            weighted[GAN_WX[c]] += CANG_W[i]
    # 十神分组
    sheng = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    mw = GAN_WX[me]
    group_map = {mw: "比劫", sheng[mw]: "食伤", ke[mw]: "财", ke[[k for k, v in ke.items() if v == mw][0]] if False else [k for k, v in ke.items() if v == mw][0]: "官杀", [k for k, v in sheng.items() if v == mw][0]: "印"}
    grouped = {v: 0.0 for v in set(group_map.values())}
    for wx, val in weighted.items():
        grouped[group_map[wx]] += val
    # 十神个数(含藏干,不含日主自身)
    cnt = {v: 0 for v in set(group_map.values())}
    for pos, (g, z) in pillars.items():
        if not (pos == "日" and g == me):
            cnt[group_map[GAN_WX[g]]] += 1
        for i, c in enumerate(CANG[z]):
            if not (pos == "日" and i == 0 and c == me):
                cnt[group_map[GAN_WX[c]]] += 1
    L.append("")
    L.append("### 1.1 五行力量与十神力量")
    L.append("")
    L.append("| 维度 | 木 | 火 | 土 | 金 | 水 |")
    L.append("|---|---|---|---|---|---|")
    L.append("| 表面(天干+地支本气, 个数) | " + " | ".join(str(surface[k]) for k in "木火土金水") + " |")
    L.append("| 含藏干加权(本气1.0/中气0.5/余气0.3) | " + " | ".join(f"{weighted[k]:.1f}" for k in "木火土金水") + " |")
    L.append("")
    L.append("**十神力量(加权值)**:" + " · ".join(f"{k} {v:.1f}" for k, v in sorted(grouped.items(), key=lambda x: -x[1])))
    L.append("")
    L.append("**十神个数(含藏干,不含日主)**:" + " · ".join(f"{k} {v} 个" for k, v in sorted(cnt.items(), key=lambda x: -x[1])))
    L.append("")
    engine_w = a["bazi"]["enrichment"]["五行统计"]
    L.append(f"- 引擎对照:surface={json.dumps(engine_w['surface'], ensure_ascii=False)} / withCangGan={json.dumps(engine_w['withCangGan'], ensure_ascii=False)}")
    L.append(f"- 脚本自算 surface={json.dumps(surface, ensure_ascii=False)}")
    L.append("")

    # 力量核对(纪律 2)
    L.append("### 1.2 力量核对(纪律 2 必做项)")
    L.append("")
    gs, ss_, cy, yy = grouped.get("官杀", 0), grouped.get("食伤", 0), grouped.get("财", 0), grouped.get("印", 0)
    bj = grouped.get("比劫", 0)
    verdicts = []
    verdicts.append(f"- **官杀制化核对**:官杀 {gs:.1f} vs 食伤 {ss_:.1f} → " +
                    ("官杀无制(食伤薄弱),逢官杀年主压力/被约束/被筛选,不主升迁兑现" if ss_ < gs * 0.5 else
                     ("官杀有制(食伤可制),逢官杀年压力可控" if ss_ < gs else "食伤力量足以制官杀,官杀年可转化为表现机会")))
    verdicts.append(f"- **比劫 vs 财**:比劫 {bj:.1f} vs 财 {cy:.1f} → " +
                    ("比劫 ≥ 财:'财官双美'类标签须降级为『财源存在但被分薄风险高』" if bj >= cy else "财 ≥ 比劫:财星可守"))
    verdicts.append(f"- **印 vs 食伤**:印 {yy:.1f} vs 食伤 {ss_:.1f} → " +
                    ("印重压食伤:表达输出类建议须加阻力提示" if yy > ss_ * 1.5 else "印不压食伤:表达输出阻力较小"))
    L += verdicts
    L.append("")

    # 命局内关系
    L.append("### 1.3 命局内关系(柱×柱,基准表核对)")
    L.append("")
    rows = []
    names = list(pillars.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            (g1, z1), (g2, z2) = pillars[names[i]], pillars[names[j]]
            zr = rel(z1, z2)
            gr = []
            if (GAN_WX[g1] == GAN_WX[g2]) and False: pass
            # 天干五合
            for pair in ["甲己", "乙庚", "丙辛", "丁壬", "戊癸"]:
                if {g1, g2} == set(pair): gr.append("天干合")
            if zr != "无" or gr:
                rows.append(f"| {names[i]}×{names[j]} | {g1}{z1} / {g2}{z2} | {'+'.join(gr) if gr else '—'} | {zr} |")
    L.append("| 柱对 | 干支 | 天干关系 | 地支关系 |")
    L.append("|---|---|---|---|")
    L += rows
    L.append("")
    return L, pillars, me, weighted, grouped, cnt

# ══════════════ 大运 & 流年核对 ══════════════
def dayun_liunian(a, pillars, me, y_from, y_to):
    L = []
    dayun = a["bazi"]["dayun"]
    L.append("## 二、大运(引擎 A 输出,脚本复核十神)")
    L.append("")
    L.append("| 序 | 大运 | 起始年 | 年龄 | 天干十神(脚本) | 引擎天干十神 | 与大运地支×命局 |")
    L.append("|---|---|---|---|---|---|---|")
    for i, d in enumerate(dayun, 1):
        g, z = d["ganZhi"]["gan"], d["ganZhi"]["zhi"]
        rels = []
        for pos, (_, pz) in pillars.items():
            r = rel(z, pz)
            if r != "无": rels.append(f"{pos}{r}")
        L.append(f"| {i} | {g}{z} | {d['startYear']} | {d['startAge']} | {shishen(me, g)} | {d.get('ganShiShen','')} | {'; '.join(rels) if rels else '—'} |")
    L.append("")

    # 当前大运
    cur = None
    for d in dayun:
        if d["startYear"] <= y_from <= d["endYear"]:
            cur = d; break
    L.append("## 三、流年 × 命局(逐年全量核对,基准表)")
    L.append("")
    if cur:
        cg, cz = cur["ganZhi"]["gan"], cur["ganZhi"]["zhi"]
        L.append(f"- 报告期起始年 {y_from} 所在大运:**{cg}{cz}**({cur['startYear']}-{cur['endYear']},{cur['startAge']} 岁起)")
        L.append("")
    L.append("| 年份 | 干支 | 太岁十神 | ×年柱 | ×月柱 | ×日柱 | ×时柱 | ×大运 | 天干关系(流年干×原局/大运) | 伏吟标记 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for y in range(y_from, y_to + 1):
        gz = ganzhi_of(y)
        g, z = gz[0], gz[1]
        cells = []
        for pos, (_, pz) in pillars.items():
            cells.append(rel(z, pz))
        # 自审查修正:×大运按逐年所在大运取(原实现全程复用报告期起始年大运,导致换运后漏算)
        dy = None
        for d in dayun:
            if d["startYear"] <= y <= d["endYear"]:
                dy = d; break
        dy_cell = "—"
        if dy:
            dyz = dy["ganZhi"]["zhi"]
            dy_cell = rel(z, dyz)
            if y == dy["startYear"]:
                i = dayun.index(dy)
                if i > 0:
                    prev = dayun[i - 1]["ganZhi"]
                    dy_cell += f"(换运年,交运前为{prev['gan']}{prev['zhi']}运:{rel(z, prev['zhi'])})"
        cells.append(dy_cell)
        # 天干关系:流年干 × 四柱干 / 当年大运干
        grels = []
        for pos, (pg, _) in pillars.items():
            gr = grel(g, pg)
            if gr != "无" and not (pos == "日" and gr == "伏吟"):
                grels.append(f"×{pos}柱{gr}" + ("(官/岁星来合我)" if pos == "日" and gr == "天干合" else ""))
        if dy:
            gr = grel(g, dy["ganZhi"]["gan"])
            if gr != "无": grels.append(f"×大运干{gr}")
        fuyin = []
        for pos, (_, pz) in pillars.items():
            if z == pz: fuyin.append(f"{pos}柱")
        if dy and z == dy["ganZhi"]["zhi"]: fuyin.append("大运")
        L.append(f"| {y} | {gz} | {shishen(me, g)} | " + " | ".join(cells) +
                 " | " + ("; ".join(grels) if grels else "—") +
                 f" | {'+'.join(fuyin) if fuyin else '—'} |")
    L.append("")
    return L, cur


def year_signals(a, pillars, me, ztab, y_from, y_to, cur, grouped):
    """逐年「机遇信号 / 阻力信号」双栏(纪律 4 脚本落地)。数据源:iztro 文本表(完整辅星)。
    信号规则(全部可复核):
      机遇:流年化禄/权/科落命宫·官禄·财帛 | 太岁五行属喜用(水木) | 与命局六合/半合喜局 | 流年命宫三方见禄存魁钺辅弼昌曲 | 流年干与原局干/大运干相合
      阻力:流年化忌落各宫(全量记录,大限宫加注) | 与命局冲/刑/破/害 | 半合忌神局 | 伏吟 | 流年命宫孤君 | 太岁五行属忌(土金) | 官杀年且官杀无制 | 流年干与原局干/大运干相冲或伏吟
    自审查修正(20260914):三方星曜改列实见星名;化忌不再只限命宫/官禄/财帛三宫;
    大限宫改取紫微盘 daXian.isCurrent(原用八字大运地支映射,方向未核);半合按五行喜忌分列;
    ×大运逐年取所在大运;新增流年干×原局干/大运干的合冲伏吟信号。
    """
    L = []
    L.append("## 三之二、逐年「机遇信号 / 阻力信号」双栏(脚本生成,纪律 4)")
    L.append("")
    # 从 iztro 文本表建立 星→宫 与 地支→星表(完整辅星)
    pos, zhi2stars = {}, {}
    for gong, g in ztab.items():
        names = re.findall(r"[\u4e00-\u9fa5]{2}", g["stars"]) + re.findall(r"[\u4e00-\u9fa5]{2}", g["aux"])
        zhi2stars[g["zhi"]] = set(names)
        for s in names:
            pos.setdefault(s, gong)
    sanhe = {"子": ["辰", "申"], "丑": ["巳", "酉"], "寅": ["午", "戌"], "卯": ["未", "亥"],
             "辰": ["子", "申"], "巳": ["丑", "酉"], "午": ["寅", "戌"], "未": ["卯", "亥"],
             "申": ["子", "辰"], "酉": ["丑", "巳"], "戌": ["寅", "午"], "亥": ["卯", "未"]}
    opp = {"子": "午", "丑": "未", "寅": "申", "卯": "酉", "辰": "戌", "巳": "亥",
           "午": "子", "未": "丑", "申": "寅", "酉": "卯", "戌": "辰", "亥": "巳"}
    xiyong = {"水", "木"}          # 身强喜泄喜财 + 调候壬甲(引擎补层:调候用神壬甲)
    jishen = {"土", "金"}          # 印与比劫为忌
    guansha_no_control = grouped.get("食伤", 0) < grouped.get("官杀", 0) * 0.5
    # 大限宫:取紫微盘当前大限所在宫(宫名),不再用八字大运地支映射
    daxian_gong = ""
    for g in a["ziwei"]["gongs"]:
        if g.get("daXian", {}).get("isCurrent"):
            daxian_gong = g["gong"].replace("(身)", "")
            break
    dayun = a["bazi"]["dayun"]
    focus = {"命宫", "官禄", "财帛"}
    L.append("| 年份 | 干支 | 机遇信号 | 阻力信号 |")
    L.append("|---|---|---|---|")
    for y in range(y_from, y_to + 1):
        gz = ganzhi_of(y); g, z = gz[0], gz[1]
        hua = SIHUA[g]
        luck, risk = [], []
        # 四化落宫:禄权科入三方主宫入机遇;化忌全量入阻力,落大限宫加注
        for h, star in zip(["禄", "权", "科", "忌"], hua):
            gong = pos.get(star)
            if not gong: continue
            if h in ("禄", "权", "科") and gong in focus:
                luck.append(f"{star}化{h}入{gong}")
            elif h in ("禄", "权", "科") and daxian_gong and gong == daxian_gong:
                luck.append(f"{star}化{h}入{gong}(大限宫)")
            if h == "忌":
                tag = f"{star}化忌入{gong}"
                if daxian_gong and gong == daxian_gong:
                    tag += "(大限宫)"
                risk.append(tag)
        # 五行喜忌
        if ZHI_WX[z] in xiyong: luck.append(f"太岁{z}({ZHI_WX[z]})属喜用")
        if ZHI_WX[z] in jishen: risk.append(f"太岁{z}({ZHI_WX[z]})属忌神")
        # 当年所在大运
        dy = None
        for d in dayun:
            if d["startYear"] <= y <= d["endYear"]:
                dy = d; break
        # 地支关系(半合按五行喜忌分列)
        def add_rel(prefix, r):
            if "六合" in r:
                luck.append(prefix + "六合")
            elif "半合" in r:
                wx = r.split("半合", 1)[1][0]
                if wx in xiyong: luck.append(prefix + r)
                else: risk.append(prefix + r + "(助忌)")
            if any(x in r for x in ("六冲", "六破", "六害", "三刑", "自刑", "相刑", "伏吟")):
                risk.append(prefix + r)
        for pname, (_, pz) in pillars.items():
            add_rel(f"与{pname}柱", rel(z, pz))
        if dy:
            dyz = dy["ganZhi"]["zhi"]
            add_rel("与大运", rel(z, dyz))
            if y == dy["startYear"]:
                risk.append("换运交接年")
        # 天干关系(流年干 × 四柱干 / 当年大运干)
        for pname, (pg, _) in pillars.items():
            gr = grel(g, pg)
            if gr == "天干合":
                luck.append(f"流年干{g}合{pname}干{pg}" + ("(岁星来合我)" if pname == "日" else ""))
            elif gr == "天干冲":
                risk.append(f"流年干{g}冲{pname}干{pg}")
            elif gr == "伏吟" and pname != "日":
                risk.append(f"流年干{g}与{pname}干伏吟")
        if dy:
            gr = grel(g, dy["ganZhi"]["gan"])
            if gr == "天干合": luck.append(f"流年干{g}合大运干{dy['ganZhi']['gan']}")
            elif gr == "天干冲": risk.append(f"流年干{g}冲大运干{dy['ganZhi']['gan']}")
            elif gr == "伏吟": risk.append(f"流年干{g}与大运干伏吟")
        # 流年命宫结构(三方列实见星名)
        trio = [z] + sanhe[z] + [opp[z]]
        stars = set()
        for tz in trio:
            stars |= zhi2stars.get(tz, set())
        if "紫微" in zhi2stars.get(z, set()) and not ({"左辅", "右弼"} & stars):
            risk.append("流年命宫在野孤君(紫微无左右)")
        hit = [s for s in ("禄存", "天魁", "天钺", "左辅", "右弼") if s in stars]
        if hit:
            luck.append("流年命宫三方见" + "、".join(hit))
        hit_cq = [s for s in ("文昌", "文曲") if s in stars]
        if hit_cq:
            luck.append("流年命宫三方见" + "、".join(hit_cq) + "(文书名望)")
        # 官杀年无制
        ss = shishen(me, g)
        if ss in ("正官", "七杀") and guansha_no_control:
            risk.append(f"太岁{ss}之年至,官杀无制→被审视/受约束(口径注:身强喜官杀的另一派读法相反)")
        L.append(f"| {y} | {gz} | " + ("; ".join(luck) if luck else "—") + " | " + ("; ".join(risk) if risk else "—") + " |")
    L.append("")
    return L

# ══════════════ 四化落宫 ══════════════
def sihua_map(a, year_gan, layer):
    """按天干取四化,并映射到紫微宫位"""
    stars = SIHUA[year_gan]
    gongs = a["ziwei"]["gongs"]
    star_pos = {}
    for g in gongs:
        for s in g.get("mainStars", []):
            star_pos[s] = g["gong"]
        for s in g.get("auxStars", []):
            nm = s if isinstance(s, str) else s.get("name", "")
            star_pos[nm] = g["gong"]
    out = []
    for hua, star in zip(["禄", "权", "科", "忌"], stars):
        out.append((hua, star, star_pos.get(star, "未在本盘主辅星列(可能为文昌/文曲/左辅/右弼等辅星)")))
    return out

# ══════════════ 紫微核对 ══════════════
def ziwei_section(a, zw_raw, y_from, y_to):
    zw = a["ziwei"]
    gongs = zw["gongs"]
    ztab, zorder = parse_ziwei_table(zw_raw)
    L = []
    L.append("## 四、紫微十二宫(数据源:ziwei-chart.js/iztro 文本表;辅星为完整列)")
    L.append("")
    L.append(f"- 五行局:{zw['wuXingJu']['name']} · 命宫:{ZHI[zw['mingGongIndex']] if isinstance(zw['mingGongIndex'], int) else zw['mingGongIndex']} · 身宫:{ZHI[zw['shenGongIndex']] if isinstance(zw['shenGongIndex'], int) else zw['shenGongIndex']}")
    L.append("")
    L.append("| 宫位 | 干支 | 主星(亮度/四化) | 辅星 | 大限(岁) |")
    L.append("|---|---|---|---|---|")
    for gong in zorder:
        g = ztab[gong]
        L.append(f"| {gong} | {g['gan']}{g['zhi']} | {g['stars'] or '—'} | {g['aux'] or '—'} | {g['daxian']} |")
    L.append("")
    # 两源互证(地支一致)
    L.append("- 数据源互证:iztro 文本表地支 vs bazi-chart 结构化:" +
             ("一致 ✓" if all(ztab[g["gong"]]["zhi"] == g["dizhi"] for g in gongs if g["gong"] in ztab) else "不一致 ✗(需人工查)"))
    L.append("")

    # 流年命宫核对(纪律 5-4)
    L.append("### 4.1 流年命宫核对(逐年,含三方四正与结构性提示)")
    L.append("")
    L.append("| 年份 | 流年支 | 流年命宫 | 该宫主星 | 三方四正 | 左辅/右弼是否在三方四正 | 结构性提示 |")
    L.append("|---|---|---|---|---|---|---|")
    zhi2gong = {g["dizhi"]: g for g in gongs}
    sanhe = {"子": ["辰", "申"], "丑": ["巳", "酉"], "寅": ["午", "戌"], "卯": ["未", "亥"],
             "辰": ["子", "申"], "巳": ["丑", "酉"], "午": ["寅", "戌"], "未": ["卯", "亥"],
             "申": ["子", "辰"], "酉": ["丑", "巳"], "戌": ["寅", "午"], "亥": ["卯", "未"]}
    opposite = {"子": "午", "丑": "未", "寅": "申", "卯": "酉", "辰": "戌", "巳": "亥",
                "午": "子", "未": "丑", "申": "寅", "酉": "卯", "戌": "辰", "亥": "巳"}
    for y in range(y_from, y_to + 1):
        z = ganzhi_of(y)[1]
        g = zhi2gong.get(z)
        if not g: continue
        trio = [z] + sanhe[z] + [opposite[z]]
        stars_in_trio = []
        for tz in trio:
            gg = zhi2gong.get(tz, {})
            stars_in_trio += [s for s in gg.get("mainStars", [])] + list(gg.get("auxStars", []) or [])
        has_zuoyou = any(s in ("左辅", "右弼") for s in stars_in_trio)
        tip = []
        if any(s == "紫微" for s in g.get("mainStars", [])) and not has_zuoyou:
            tip.append("紫微在流年命宫而无左右辅弼同会=『在野孤君』:求人不易、独自扛、贵人助力打折")
        if not tip: tip.append("—")
        L.append(f"| {y} | {z} | {g['gong']}({g['tiangan']}{z}) | {'、'.join(g.get('mainStars', []) or ['无主星'])} | {'、'.join(trio)} | {'是' if has_zuoyou else '否'} | {'; '.join(tip)} |")
    L.append("")

    # 四化落宫(本命/当前大限/逐年)
    L.append("### 4.2 四化落宫(本命 / 大限 / 流年,按四化规则表)")
    L.append("")
    me_gan = a["bazi"]["siZhu"]["year"]["gan"]
    L.append(f"- 本命年干 **{me_gan}**:")
    for hua, star, gong in sihua_map(a, me_gan, "本命"):
        L.append(f"  - 化{hua}:**{star}** → {gong}")
    cur = None
    for g in gongs:
        dx = g.get("daXian", {})
        if dx.get("isCurrent"): cur = g
    if cur:
        L.append(f"- 当前大限命宫 **{cur['gong']}({cur['tiangan']}{cur['dizhi']})**。")
        L.append(f"  (标准取法:大限四化以「大限命宫之宫干」**{cur['tiangan']}** 按四化表起用。此前报告曾误用官禄宫干,特此标注。)")
        for hua, star, gong in sihua_map(a, cur["tiangan"], "大限"):
            L.append(f"  - 化{hua}:**{star}** → {gong}")
    L.append("- 流年四化(逐年):")
    for y in range(y_from, y_to + 1):
        g = ganzhi_of(y)[0]
        items = sihua_map(a, g, "流年")
        L.append(f"  - {y} {ganzhi_of(y)}:" + " / ".join(f"{star}化{hua}→{gong}" for hua, star, gong in items))
    L.append("")
    return L, gongs, zhi2gong

# ══════════════ 格局判定(按知识库必须条件) ══════════════
def find_star_gong(gongs, star):
    for g in gongs:
        if star in (g.get("mainStars", []) or []): return g["dizhi"]
        aux = g.get("auxStars", []) or []
        if star in aux: return g["dizhi"]
    return None

def pattern_section(gongs, zhi2gong):
    L = []
    L.append("## 五、格局条件核对(按 references/紫微格局知识库.md 必须条件)")
    L.append("")
    adjacent = {"子": ("亥", "丑"), "丑": ("子", "寅"), "寅": ("丑", "卯"), "卯": ("寅", "辰"),
                "辰": ("卯", "巳"), "巳": ("辰", "午"), "午": ("巳", "未"), "未": ("午", "申"),
                "申": ("未", "酉"), "酉": ("申", "戌"), "戌": ("酉", "亥"), "亥": ("戌", "子")}
    ming = find_star_gong.__self_ming if False else None
    # 命宫 = 宫名"命宫"
    ming_gong = next((g for g in gongs if g["gong"] == "命宫"), None)
    ming_zhi = ming_gong["dizhi"]
    prev_zhi, next_zhi = adjacent[ming_zhi]
    pos = {}
    for g in gongs:
        for s in (g.get("mainStars", []) or []): pos[s] = g["dizhi"]
        for s in (g.get("auxStars", []) or []): pos[s] = g["dizhi"]

    def clamp(name, cond=None, detail="", need_manual=False):
        if need_manual:
            L.append(f"| {name} | 需人工 | {detail} |")
        else:
            L.append(f"| {name} | {'满足 ✓' if cond else '不满足 ✗'} | {detail} |")

    L.append("| 格局 | 判定 | 依据(脚本计算) |")
    L.append("|---|---|---|")
    # 夹宫类
    for name, s1, s2 in [("昌曲夹命", "文昌", "文曲"), ("辅弼夹命", "左辅", "右弼"),
                          ("魁钺夹命", "天魁", "天钺"), ("日月夹命", "太阳", "太阴"),
                          ("火铃夹命", "火星", "铃星"), ("空劫夹命", "地空", "地劫")]:
        z1, z2 = pos.get(s1), pos.get(s2)
        ok = {z1, z2} == {prev_zhi, next_zhi}
        clamp(name, ok, f"{s1}在{z1 or '—'}、{s2}在{z2 or '—'};命宫在{ming_zhi}(前后宫={prev_zhi}/{next_zhi})")
    # 坐命/坐宫类
    clamp("紫微入命", pos.get("紫微") == ming_zhi, f"紫微在{pos.get('紫微') or '—'},命宫在{ming_zhi}")
    clamp("禄存守命", pos.get("禄存") == ming_zhi, f"禄存在{pos.get('禄存') or '—'}")
    clamp("天马入命", pos.get("天马") == ming_zhi, f"天马在{pos.get('天马') or '—'}")
    clamp("昌曲坐命", pos.get("文昌") == ming_zhi and pos.get("文曲") == ming_zhi, f"昌在{pos.get('文昌') or '—'}、曲在{pos.get('文曲') or '—'}")
    clamp("马头带箭", pos.get("擎羊") == "午" and ming_zhi == "午", f"擎羊在{pos.get('擎羊') or '—'},命宫在{ming_zhi}")
    # 同宫类
    for name, s1, s2 in [("紫府同宫", "紫微", "天府"), ("廉贞天相格", "廉贞", "天相"),
                          ("武曲七杀", "武曲", "七杀"), ("天同天梁格", "天同", "天梁"),
                          ("巨日同宫", "巨门", "太阳"), ("日月同宫", "太阳", "太阴"),
                          ("武贪格", "武曲", "贪狼")]:
        z1, z2 = pos.get(s1), pos.get(s2)
        clamp(name, z1 is not None and z1 == z2, f"{s1}在{z1 or '—'}、{s2}在{z2 or '—'}(需同宫)")
    # 铃贪格/火贪: 贪狼与火铃同宫
    gl = pos.get("贪狼")
    clamp("铃贪格(贪狼+铃星同宫)", gl is not None and gl == pos.get("铃星"), f"贪狼在{gl or '—'},铃星在{pos.get('铃星') or '—'}")
    clamp("火贪格(贪狼+火星同宫)", gl is not None and gl == pos.get("火星"), f"贪狼在{gl or '—'},火星在{pos.get('火星') or '—'}")
    # 石中隐玉: 巨门坐命子/午
    clamp("石中隐玉", pos.get("巨门") == ming_zhi and ming_zhi in ("子", "午"), f"巨门在{pos.get('巨门') or '—'},命宫在{ming_zhi}")
    # 明珠出海: 命宫未且空宫,对宫丑为日月同度
    ming_empty = not (ming_gong.get("mainStars") or [])
    opp = zhi2gong.get({"未": "丑", "丑": "未"}.get(ming_zhi, ""), {})
    opp_stars = opp.get("mainStars", []) or []
    clamp("明珠出海", ming_zhi == "未" and ming_empty and set(["太阳", "太阴"]).issubset(set(opp_stars)),
          f"命宫{ming_zhi}(空宫={ming_empty}),对宫主星={opp_stars}")
    # 三合会照类
    sanhe = {"子": ["辰", "申"], "丑": ["巳", "酉"], "寅": ["午", "戌"], "卯": ["未", "亥"],
             "辰": ["子", "申"], "巳": ["丑", "酉"], "午": ["寅", "戌"], "未": ["卯", "亥"],
             "申": ["子", "辰"], "酉": ["丑", "巳"], "戌": ["寅", "午"], "亥": ["卯", "未"]}
    opp_zhi = {"子": "午", "丑": "未", "寅": "申", "卯": "酉", "辰": "戌", "巳": "亥",
               "午": "子", "未": "丑", "申": "寅", "酉": "卯", "戌": "辰", "亥": "巳"}
    def trio_stars():
        zs = [ming_zhi] + sanhe[ming_zhi] + [opp_zhi[ming_zhi]]
        out = []
        for z in zs:
            gg = zhi2gong.get(z, {})
            out += [s for s in (gg.get("mainStars", []) or [])] + list(gg.get("auxStars", []) or [])
        return set(out)
    ts = trio_stars()
    clamp("杀破狼(三星会命宫三方四正)", {"七杀", "破军", "贪狼"}.issubset(ts), f"命宫三方四正星曜={sorted(ts)}")
    clamp("机月同梁(四星会命宫三方四正)", {"天机", "太阴", "天同", "天梁"}.issubset(ts), f"命宫三方四正星曜={sorted(ts)}")
    have3 = {"天机", "太阴", "天同", "天梁"} & ts
    clamp("机月同梁三星会", len(have3) >= 3, f"会到={sorted(have3)}(未会={sorted({'天机','太阴','天同','天梁'} - have3)})")
    clamp("府相朝垣(天府+天相分守命宫三方,不同宫)", ("天府" in ts and "天相" in ts and pos.get("天府") != pos.get("天相")), f"天府在{pos.get('天府')},天相在{pos.get('天相')}")
    clamp("阳梁昌禄(太阳/天梁/文昌/禄存齐会三方四正)", {"太阳", "天梁", "文昌", "禄存"}.issubset(ts), f"命宫三方四正星曜={sorted(ts)}")
    clamp("君臣庆会(紫微入命+左右同会三方四正)", pos.get("紫微") == ming_zhi and "左辅" in ts and "右弼" in ts, f"紫微在{pos.get('紫微')},左辅/右弼会命={('左辅' in ts)}/{('右弼' in ts)}")
    clamp("双禄朝垣(化禄+禄存同会命宫三方四正)", need_manual=True, detail="需先定本届四化(本命/大限/流年)化禄星,再判是否与禄存同会三方四正")
    clamp("三奇加会(禄权科齐会命宫三方四正)", need_manual=True, detail="需先定本届四化三吉星位置")
    clamp("廉杀羊(廉贞+七杀+擎羊会命宫三方四正)", "廉贞" in ts and "七杀" in ts and "擎羊" in ts, f"命宫三方四正星曜={sorted(ts)}")
    clamp("巨火羊(巨门+火星+擎羊会命宫三方四正)", "巨门" in ts and "火星" in ts and "擎羊" in ts, f"命宫三方四正星曜={sorted(ts)}")
    clamp("铃昌陀武(铃星+文昌+陀罗+武曲齐会)", {"铃星", "文昌", "陀罗", "武曲"}.issubset(ts), f"命宫三方四正星曜={sorted(ts)}")
    clamp("辅弼同会(左右同会命宫三方四正)", "左辅" in ts and "右弼" in ts, f"命宫三方四正星曜={sorted(ts)}")
    clamp("魁钺同会(魁钺同会命宫三方四正)", "天魁" in ts and "天钺" in ts, f"命宫三方四正星曜={sorted(ts)}")
    L.append("")
    return L

# ══════════════ 主流程 ══════════════
def selftest():
    """基准表自检(防回归):阴阳→十神、地支关系表、干支序数。数字全错则 exit 1。
    用法:python3 chart-audit.py --selftest"""
    cases = [
        (shishen("甲", "甲"), "比肩"), (shishen("甲", "乙"), "劫财"),
        (shishen("甲", "丙"), "食神"), (shishen("甲", "丁"), "伤官"),
        (shishen("甲", "戊"), "偏财"), (shishen("甲", "己"), "正财"),
        (shishen("甲", "庚"), "七杀"), (shishen("甲", "辛"), "正官"),
        (shishen("甲", "壬"), "偏印"), (shishen("甲", "癸"), "正印"),
        (rel("午", "酉"), "无"),            # 午与酉无关系(曾误作"午酉破")
        (rel("酉", "卯"), "六冲"), (rel("子", "丑"), "六合"),
        (rel("卯", "午"), "六破"), (rel("子", "未"), "六害"),
        (rel("寅", "巳"), "六害+三刑"), (rel("午", "午"), "自刑+伏吟"),
        (rel("卯", "辰"), "六害"), (rel("辰", "辰"), "自刑+伏吟"),
        (grel("丙", "辛"), "天干合"), (grel("辛", "乙"), "天干冲"), (grel("丁", "丁"), "伏吟"),
        (ganzhi_of(1984), "甲子"), (ganzhi_of(2026), "丙午"), (ganzhi_of(2044), "甲子"),
    ]
    for i, (got, want) in enumerate(cases, 1):
        if got != want:
            print(f"FAIL #{i}: got {got!r}, want {want!r}"); return 1
    # 复合关系
    if "半合木局" not in rel("卯", "未"): print("FAIL: 卯未半合木局"); return 1
    if not {"六合", "六破", "三刑"} <= set(rel("巳", "申").split("+")): print("FAIL: 巳申三重关系"); return 1
    print(f"selftest OK ({len(cases)} cases + 2 compound)")
    return 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    ap = argparse.ArgumentParser()
    ap.add_argument("--solar", required=True)
    ap.add_argument("--time", required=True, help="HH:MM")
    ap.add_argument("--gender", default="男")
    ap.add_argument("--place", default="北京", help="出生地(用于紫微真太阳时校正)")
    ap.add_argument("--from", dest="yfrom", type=int, default=2026)
    ap.add_argument("--to", dest="yto", type=int, default=2036)
    ap.add_argument("--json-out")
    args = ap.parse_args()
    hh, mm = [int(x) for x in args.time.split(":")]

    a, b, zw_raw = load_engines(args.solar, hh, mm, args.gender, args.place)
    L = ["# 计算底稿(chart-audit.py 生成,客观计算层)", "",
         f"- 输入:{args.solar} {args.time} {args.gender} · 报告期 {args.yfrom}-{args.yto}",
         f"- 引擎:bazi-chart.js(Yiqi core)/ bazi-mcp-chart.mjs(tyme4ts)/ ziwei-chart.js(iztro)", ""]
    sec, pillars, me, weighted, grouped, cnt = bazi_section(a, b)
    L += sec
    sec, cur = dayun_liunian(a, pillars, me, args.yfrom, args.yto)
    L += sec
    L += year_signals(a, pillars, me, parse_ziwei_table(zw_raw)[0], args.yfrom, args.yto, cur, grouped)
    sec, gongs, zhi2gong = ziwei_section(a, zw_raw, args.yfrom, args.yto)
    L += sec
    L += pattern_section(gongs, zhi2gong)

    out = "\n".join(L)
    md_path = os.path.join("/tmp", f"chart-audit-{args.solar.replace('-','')}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(out)
    if args.json_out:
        json.dump({"pillars": pillars, "weighted": weighted, "grouped": grouped,
                   "count": cnt, "audit_md": md_path}, open(args.json_out, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    print(out)
    sys.stderr.write(f"\n[底稿已写入] {md_path}\n")

if __name__ == "__main__":
    main()
