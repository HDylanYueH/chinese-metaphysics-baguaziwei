# Chinese Metaphysics BaziZiwei Skill(八字 + 紫微斗数命理分析)

> **🌐 语言:** 简体中文 | [English (README.md)](README.md)

中国传统命理分析与人生策略顾问 Skill(八字 + 紫微斗数)。遵循 [SKILL.md 开放标准](https://code.claude.com/docs/en/skills),可装入 Hermes / Claude Code / Claude Desktop / Codex / Cursor / OpenClaw 等支持该标准的 AI Agent。

本 Skill 解决"大模型单独做不好的事":**排盘由本地算法完成(不让 LLM 猜),LLM 只做解读**。

## 特性

- **本地排盘,不靠 LLM 猜**:
  - 八字四柱/十神/长生/纳音/藏干/大运 —— `scripts/bazi-chart.js`(Yiqi core 内核)
  - 紫微十二宫/主辅星/亮度/四化/大限 —— `scripts/ziwei-chart.js`(iztro 内核)与 `bazi-chart.js` 内置紫微部分(两套独立引擎,可交叉印证)
- **计算底稿(`scripts/chart-audit.py`,客观计算层)**:地支关系全表、十神力量核对(官杀制化/比劫与财/印与食伤)、四化落宫、格局条件判定、逐年「机遇/阻力」双栏信号;内置 `--selftest` 校验基准表
- **周报底稿(`scripts/week-audit.py`)**:7 天窗口的日粒度 Markdown 计算底稿——逐日干支、十神、黄历引擎核验的农历、节气、与命局/大运/流年的关系,以及「机遇/阻力」双栏信号;关系表复用 `chart-audit.py`,基准表只有一份
- **交付终检(`scripts/verify-report.py`)**:按报告规范校验生成的 HTML(符号白名单、字号阶梯、标签配对、SVG 可访问性、无外链资源),并按「日期+星期+干支+十神」四元组逐行回勾 MD / HTML / 底稿三方一致;exit 0 才算可交付
- **八字补层**:格局 / 旺衰评分 / 调候用神 / 五行统计 / 天干地支关系(合冲刑害)/ 整柱盖头截脚,由算法计算而非模型记忆推断
- **紫微知识库**:41 个格局(必须/加分/破格三层结构 + 古籍出处)、十天干四化表、古籍原文精选(骨髓赋/紫微斗数全集/全书,Public Domain)、倪海夏天纪/人纪/地纪体系知识、合盘方法论
- **计算真实性门槛**:`user-provided` / `tool-verified` / `unverified` 三态,排盘后要求与独立工具(问真/元亨利贞/文墨天机)交叉核验,禁止凭空伪造命盘
- **完整报告输出**:Markdown + 自包含 HTML(含周报可视化规范、三条现实路线建议、大白话总结)

## 安装

```bash
# 1. 将本仓库放入你的 Agent skill 目录(如 ~/.hermes/skills/ 或 Claude 的 skills/)
git clone https://github.com/HDylanYueH/chinese-metaphysics-baguaziwei.git

# 2. 安装排盘依赖(两个脚本各需一个依赖包)
cd scripts && npm install        # iztro(紫微排盘)
cd bazi-calculator && npm install
cd ../bazi-mcp-src && npm install   # tyme4ts / date-fns-tz / cantian-tymext(第二八字引擎 + 黄历) # lunar-typescript(八字历法)
```

## 用法

```bash
# 八字 + 紫微(含格局/旺衰/调候补层)
node scripts/bazi-chart.js "1990-1-1" 16 36 男
node scripts/bazi-chart.js "1990-1-1" 16 36 女 --lunar --json

# 紫微(iztro 引擎)
node scripts/ziwei-chart.js "1990-1-1" 16 0 男 "北京"

# 计算底稿(客观计算层;加 --json-out <路径> 输出 JSON)
python3 scripts/chart-audit.py --solar "1990-1-1" --time 14:30 --gender 男 --from 2026 --to 2036

# 基准表自检
python3 scripts/chart-audit.py --selftest

# 7 天周报底稿(输出 Markdown 到 stdout;--dayun 可选,不填自动从引擎取)
python3 scripts/week-audit.py --start 2026-09-21 --days 7 --solar "1990-1-1" --time 14:30 --gender 男 --place "北京"

# 交付终检:HTML 规范 + MD/HTML/底稿逐行回勾(exit 0 = 可交付)
python3 scripts/verify-report.py --html report.html --md report.md --base week-audit-2026-09-21.md

# 基准表与回勾匹配规则自检
python3 scripts/chart-audit.py --selftest
python3 scripts/verify-report.py --selftest
```

Agent 使用:在对话中触发 Skill(提及八字/紫微/命理/排盘等关键词),Skill 会调用本地脚本排盘,交叉核验后输出结构化分析报告。

## 🙏 致谢

本项目站在以下开源成果之上,特此致谢:

**排盘引擎**

- 排盘核心算法源自 [Yiqi 八字紫微排盘系统](https://github.com/dzcmemory-web/bazi-ziwei-skill)(MIT 协议),详见 `scripts/bazi-calculator/NOTICE`
- 紫微排盘内核基于 [iztro](https://github.com/SylarLong/iztro)(MIT)
- 农历换算依赖 [lunar-typescript](https://github.com/6tail/lunar-typescript)(MIT)
- 八字第二引擎基于 [bazi-mcp](https://github.com/cantian-ai/bazi-mcp)(参天 AI,ISC 协议,tyme4ts 内核,含黄历/八字反推能力)

**数据与知识库(attribution)**

- 紫微格局知识库、四化规则、古籍原文、倪海夏体系知识源自 [ziwei-doushu](https://github.com/Renhuai123/ziwei-doushu)(紫微斗数开源排盘引擎 · 作者:王多鱼AI)——数据自由使用,要求署名来源,商用注明数据来源即可
- 古籍原文(骨髓赋/紫微斗数全集/全书)为明代刊本公版古籍(Public Domain)

本仓库的封装脚本(SKILL.md、ziwei-chart.js、bazi-chart.js、references 转换产物)为原创,按 MIT 协议授权。

## 免责声明

命理分析为传统文化与自我反思工具,不替代医疗、法律、投资等专业建议。所有结论仅表达倾向与主题,不构成任何事件的必然预测。

## 许可

MIT License(见 [LICENSE](./LICENSE))。第三方组件许可见各来源与 `scripts/bazi-calculator/NOTICE`。
