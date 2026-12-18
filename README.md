# Chinese Metaphysics BaziZiwei Skill

> **🌐 Language:** English | [中文版 (README.zh-CN.md)](README.zh-CN.md)

Traditional Chinese metaphysics analysis & life strategy consultant Skill (BaZi + Zi Wei Dou Shu). Follows the open [SKILL.md standard](https://code.claude.com/docs/en/skills), compatible with Hermes / Claude Code / Claude Desktop / Codex / Cursor / OpenClaw and other SKILL.md-capable AI agents.

This Skill solves what LLMs do poorly on their own: **chart calculation is done by local algorithms (never guessed by the LLM), and the LLM only interprets**.

## Features

- **Local chart calculation, no LLM guessing**:
  - BaZi (Four Pillars) / Shi Shen / Chang Sheng / Na Yin / hidden stems / Da Yun — `scripts/bazi-chart.js` (Yiqi core)
  - Zi Wei Dou Shu 12 palaces / main & minor stars / brightness / Si Hua / Da Xian — `scripts/ziwei-chart.js` (iztro) plus the built-in Zi Wei module of `bazi-chart.js` (two independent engines, cross-verifiable)
- **Calculation audit sheet** (`scripts/chart-audit.py`): exhaustive stem/branch relations, ten-god strength checks (officer/rob-wealth/output balance), Si Hua placement by palace, pattern-condition verdicts, per-year opportunity/risk dual-column signals; ships with a built-in `--selftest` for its reference tables
- **Weekly audit sheet** (`scripts/week-audit.py`): day-granularity Markdown worksheet for 7-day windows — per-day ganzhi, ten-god, almanac-verified lunar date, jieqi, relations against the natal chart / current Da Yun / current year, and opportunity/risk dual-column signals; reuses `chart-audit.py`'s relation tables so there is only one source of truth
- **Delivery gate** (`scripts/verify-report.py`): checks the generated HTML against the report spec (emoji whitelist, font-size ladder, tag balance, SVG accessibility, no external assets) and cross-checks the Markdown / HTML / worksheet row-by-row on the date + weekday + ganzhi + ten-god tuple; exit code 0 means the report is ready to deliver
- **BaZi enrichment layer**: Ge Ju (pattern) / strength scoring / Tiao Hou (seasonal adjuster) / five-element stats / heavenly-stem & earthly-branch relations / pillar covers — computed by algorithm, not memory
- **Zi Wei knowledge base**: 41 patterns (required/bonus/breaking conditions + classical sources), 10-stem Si Hua table, classical text excerpts (Gu Sui Fu / Zi Wei Dou Shu Quan Ji / Quan Shu, Public Domain), Ni Hai Xia Tian Ji / Ren Ji / Di Ji system knowledge, synastry methodology
- **Calculation authenticity gate**: `user-provided` / `tool-verified` / `unverified` three states; cross-verification with independent tools (Wen Zhen / Yuan Heng Li Zhen / Wen Mo Tian Ji) required before interpretation; fabrication of charts is forbidden
- **Full report output**: Markdown + self-contained HTML (weekly report visualization spec, 3-path recommendations, plain-language summary)

## Installation

```bash
# 1. Put this repo into your agent's skill directory (e.g. ~/.hermes/skills/ or Claude skills/)
git clone https://github.com/HDylanYueH/chinese-metaphysics-baguaziwei.git

# 2. Install chart-calculation dependencies (one package per script)
cd scripts && npm install          # iztro (Zi Wei)
cd bazi-calculator && npm install  # lunar-typescript (lunar calendar)
cd ../bazi-mcp-src && npm install   # tyme4ts / date-fns-tz / cantian-tymext (2nd BaZi engine + almanac)
```

## Usage

```bash
# BaZi + Zi Wei (with pattern/strength/seasonal enrichment)
node scripts/bazi-chart.js "1990-1-1" 16 36 男
node scripts/bazi-chart.js "1990-1-1" 16 36 女 --lunar --json

# Zi Wei only (iztro engine)
node scripts/ziwei-chart.js "1990-1-1" 16 0 男 "Beijing"

# Full calculation audit sheet (Markdown; add --json-out <path> for JSON)
python3 scripts/chart-audit.py --solar "1990-1-1" --time 14:30 --gender 男 --from 2026 --to 2036

# Reference-table self-test
python3 scripts/chart-audit.py --selftest

# 7-day weekly worksheet (Markdown to stdout; --dayun optional, auto-detected if omitted)
python3 scripts/week-audit.py --start 2026-09-21 --days 7 --solar "1990-1-1" --time 14:30 --gender 男 --place "Beijing"

# Delivery gate: HTML spec + MD/HTML/worksheet row-by-row cross-check (exit 0 = ready)
python3 scripts/verify-report.py --html report.html --md report.md --base week-audit-2026-09-21.md

# Self-tests for the reference tables and the row-matching rules
python3 scripts/chart-audit.py --selftest
python3 scripts/verify-report.py --selftest
```

Agent usage: trigger the Skill in conversation (mention 八字/紫微/命理/排盘 etc.); the Skill runs the local scripts, cross-verifies the chart, then outputs a structured analysis report.

## 🙏 Acknowledgements

This project stands on the following open-source works:

**Chart engines**

- Chart core algorithms from [Yiqi BaZi & Zi Wei chart system](https://github.com/dzcmemory-web/bazi-ziwei-skill) (MIT), see `scripts/bazi-calculator/NOTICE`
- Zi Wei engine based on [iztro](https://github.com/SylarLong/iztro) (MIT)
- Lunar calendar conversion via [lunar-typescript](https://github.com/6tail/lunar-typescript) (MIT)
- Second BaZi engine based on [bazi-mcp](https://github.com/cantian-ai/bazi-mcp) (Cantian AI, ISC, tyme4ts core; adds almanac and BaZi reverse-lookup)

**Data & knowledge base (attribution)**

- Zi Wei pattern library, Si Hua rules, classical texts and Ni Hai Xia system knowledge from [ziwei-doushu](https://github.com/Renhuai123/ziwei-doushu) — Zi Wei Dou Shu open-source chart engine, author: 王多鱼AI. Data is free to use with attribution to the source.
- Classical texts (Gu Sui Fu / Zi Wei Dou Shu Quan Ji / Quan Shu) are Ming-dynasty public-domain works (Public Domain).

The wrapper scripts in this repo (SKILL.md, ziwei-chart.js, bazi-chart.js, converted references) are original work, licensed under MIT.

## Disclaimer

Fortune-telling analysis is a cultural and self-reflection tool, not a substitute for professional medical, legal, or investment advice. All conclusions express tendencies and themes only, and do not constitute predictions of any event.

## License

MIT License (see [LICENSE](./LICENSE)). Third-party component licenses are documented in their sources and `scripts/bazi-calculator/NOTICE`.
