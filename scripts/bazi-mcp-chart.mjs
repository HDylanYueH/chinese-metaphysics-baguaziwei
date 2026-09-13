#!/usr/bin/env node
/**
 * bazi-mcp-chart.js — 第三排盘引擎(参天 bazi-mcp 内核,tymelytics tyme4ts)
 * 来源: https://github.com/cantian-ai/bazi-mcp (ISC)
 *
 * 用法:
 *   node bazi-mcp-chart.js "<公历 YYYY-M-D>" <时> [分] [男|女]      # 八字全量(默认)
 *   node bazi-mcp-chart.js --lunar "<农历 Y-M-D>" <时> [分] [男|女] # 农历输入
 *   node bazi-mcp-chart.js --calendar [YYYY-M-D]                    # 黄历
 *   node bazi-mcp-chart.js --reverse "<四柱>"                       # 八字反推公历时间
 *   node bazi-mcp-chart.js --compact ...                            # 只输出关键字段
 */
import { getBaziDetail, getChineseCalendar, getSolarTimes } from './bazi-mcp-src/dist/index.js';

const args = process.argv.slice(2);
const idx = (i) => args[i] ?? '';

/** 日期归一化:1990-1-1 → 1990-01-01(引擎 B 内部要求 ISO 格式) */
function normDate(s) {
  const m = String(s).match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  return m ? `${m[1]}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}` : s;
}

function compact(r) {
  const day = r['日柱'];
  return {
    阳历: r['阳历'],
    农历: r['农历'],
    八字: r['八字'],
    生肖: r['生肖'],
    日主: r['日主'],
    四柱: {
      年: { 干支: r['年柱']['干支'], 天干十神: r['年柱']['天干']?.['十神'], 地支藏干: r['年柱']['地支']?.['藏干'] },
      月: { 干支: r['月柱']['干支'], 天干十神: r['月柱']['天干']?.['十神'], 地支藏干: r['月柱']['地支']?.['藏干'] },
      日: { 干支: r['日柱']['干支'], 天干十神: r['日柱']['天干']?.['十神'], 地支藏干: r['日柱']['地支']?.['藏干'] },
      时: { 干支: r['时柱']['干支'], 天干十神: r['时柱']['天干']?.['十神'], 地支藏干: r['时柱']['地支']?.['藏干'] },
    },
    命宫: r['命宫'],
    身宫: r['身宫'],
    胎元: r['胎元'],
    胎息: r['胎息'],
    大运: { 起运日期: r['大运']['起运日期'], 起运年龄: r['大运']['起运年龄'], 大运: r['大运']['大运'] },
    神煞: r['神煞'],
    刑冲合会: r['刑冲合会'],
  };
}

async function main() {
  const isLunar = args.includes('--lunar');
  const isCal = args.includes('--calendar');
  const isRev = args.includes('--reverse');
  const isCompact = args.includes('--compact');

  if (isCal) {
    const date = args[args.indexOf('--calendar') + 1];
    const cal = getChineseCalendar(date ? `${normDate(date)}T12:00:00+08:00` : undefined);
    console.log(JSON.stringify(cal, null, 2));
    return;
  }
  if (isRev) {
    const bazi = args[args.indexOf('--reverse') + 1];
    const times = await getSolarTimes({ bazi });
    console.log(JSON.stringify({ 八字: bazi, 公历时间列表: times }, null, 2));
    return;
  }

  const date = normDate(isLunar ? args[args.indexOf('--lunar') + 1] : args[0]);
  const off = isLunar ? 1 : 0;
  const hour = parseInt(idx(off + 1), 10);
  const minute = parseInt(idx(off + 2), 10) || 0;
  const gender = (idx(off + 3) || '男') === '女' ? 0 : 1;
  const iso = `${date}T${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}:00+08:00`;

  const data = isLunar ? { lunarDatetime: `${date} ${hour}:${minute}:00`, gender } : { solarDatetime: iso, gender };
  const r = await getBaziDetail(data);
  console.log(JSON.stringify(isCompact ? compact(r) : r, null, 2));
}

main().catch((e) => { console.error(e.message); process.exit(1); });
