#!/usr/bin/env node
/**
 * 八字+紫微本地排盘脚本(含格局补层)
 * 内核:Yiqi core(MIT,来自 bazi-ziwei-skill 仓库,https://github.com/dzcmemory-web/bazi-ziwei-skill)
 * 依赖:lunar-typescript(已装于 scripts/bazi-calculator/node_modules)
 * 用法:
 *   node bazi-chart.js "<公历 YYYY-M-D>" <时> [分] [男|女] [--lunar] [--tz=8] [--json]
 * 例:
 *   node bazi-chart.js "1990-1-1" 16 36 男
 *   node bazi-chart.js "1990-1-1" 16 36 男 --json
 * 输出:Markdown(四柱/十神/藏干/纳音/大运 + 格局/旺衰/调候/刑冲合害补层 + 紫微盘)+ JSON(加 --json)
 * 核验要求:排盘后必须与独立工具(问真/元亨利贞/文墨天机)交叉核验关键字段(四柱、大运起运、命宫、五行局、四化),一致才可解读,计算状态记 tool-verified。
 */
const path = require('path');
const CALC = path.join(__dirname, 'bazi-calculator');
const { createChart } = require(path.join(CALC, 'dist/yiqi-core/index'));
const { getZhiCangGanFull } = require(path.join(CALC, 'dist/yiqi-core/bazi'));
const { enrichBazi } = require(path.join(CALC, 'dist/bazi-enrich/enrich'));

const args = process.argv.slice(2);
if (args.length < 3) {
  console.error('用法:node bazi-chart.js "<公历 YYYY-M-D>" <时> [分] [男|女] [--lunar] [--tz=8] [--json]');
  process.exit(1);
}
const [y, m, d] = args[0].split('-').map(Number);
const hour = parseInt(args[1], 10);
const minute = args[2] ? parseInt(args[2], 10) || 0 : 0;
const genderArg = args[3] || '男';
const gender = genderArg === '女' || genderArg === 'female' ? 'female' : 'male';
const isLunar = args.includes('--lunar');
const tzArg = args.find(a => a.startsWith('--tz='));
const timeZone = tzArg ? parseInt(tzArg.split('=')[1], 10) : 8;
const wantJson = args.includes('--json');

const birthInfo = { year: y, month: m, day: d, hour, minute, isLunar, gender, timeZone };
// 静默 yiqi-core 内部调试日志(🔍 行,走 console.error 通道)
const origLog = console.log, origErr = console.error;
console.log = () => {}; console.error = () => {};
const chart = createChart(birthInfo);
console.log = origLog; console.error = origErr;
const b = chart.bazi;
const dm = b.dayMaster;
const z = b.siZhu;
b.cangGan = {
  year: getZhiCangGanFull(z.year.zhi, dm),
  month: getZhiCangGanFull(z.month.zhi, dm),
  day: getZhiCangGanFull(z.day.zhi, dm),
  hour: getZhiCangGanFull(z.hour.zhi, dm),
};
for (const d2 of b.dayun || []) if (d2.startAge !== undefined && d2.endAge === undefined) d2.endAge = d2.startAge + 9;
const siZhuForEnrich = { '年': z.year, '月': z.month, '日': z.day, '时': z.hour };
b.enrichment = enrichBazi(siZhuForEnrich);

if (wantJson) { console.log(JSON.stringify(chart, null, 2)); process.exit(0); }

const G = (x) => x.gan + x.zhi;
const lines = [];
lines.push(`# 八字+紫微命盘(本地排盘 · Yiqi core 内核)`);
lines.push('');
lines.push(`- 出生:${y}-${m}-${d} ${hour}:${String(minute).padStart(2, '0')}(${isLunar ? '农历' : '公历'},UTC+${timeZone}) | 性别:${genderArg === '女' ? '女' : '男'}`);
lines.push(`- 四柱:${G(z.year)} ${G(z.month)} ${G(z.day)} ${G(z.hour)} | 日主:${dm}`);
lines.push(`- 十神:年${b.shiShen.year} 月${b.shiShen.month} 日${b.shiShen.day} 时${b.shiShen.hour}`);
lines.push(`- 长生:年${b.zhangSheng.year} 月${b.zhangSheng.month} 日${b.zhangSheng.day} 时${b.zhangSheng.hour} | 纳音:年${b.naYin.year} 月${b.naYin.month} 日${b.naYin.day} 时${b.naYin.hour}`);
lines.push(`- 大运:${b.dayunStart} 岁起运 → ${b.dayun.map(x => `${G(x.ganZhi)}(${x.startAge}岁)`).join('、')}`);
lines.push('- 说明:本盘由本地脚本排定,解读前须与问真/元亨利贞/文墨天机交叉核验关键字段(四柱、大运起运、命宫、五行局、四化),一致后计算状态为 tool-verified。');
lines.push('');

// 八字补层
const en = b.enrichment || {};
lines.push('## 八字补层(格局/旺衰/调候)');
lines.push('');
lines.push('| 维度 | 结果 |');
lines.push('|---|---|');
if (en.格局) {
  const g2 = en.格局;
  lines.push(`| 格局 | ${g2.primary}(置信:${g2.confidence || '-'})${g2.basis ? ' — ' + g2.basis : ''}${(g2.notes || []).length ? ';注:' + g2.notes.join(';') : ''} |`);
}
if (en.旺衰) lines.push(`| 旺衰 | ${en.旺衰.score} 分,${en.旺衰.verdict}(置信:${en.旺衰.confidence || '-'}) |`);
if (en.调候用神) lines.push(`| 调候用神 | ${en.调候用神.join('、')} |`);
if (en.五行统计) {
  const w = en.五行统计;
  lines.push(`| 五行统计 | 表面:${JSON.stringify(w.surface)};含藏干:${JSON.stringify(w.withCangGan)};缺:${(w.missing || []).join('、') || '无'};最强:${(w.strongest || []).join('、')} |`);
}
if (en.五行旺相) lines.push(`| 五行旺相 | ${JSON.stringify(en.五行旺相)} |`);
if (en.天干关系) lines.push(`| 天干关系 | ${en.天干关系.map(r => `${r.type}(${r.gans.join('')},${r.pillars.join('')})`).join(';') || '无' } |`);
if (en.地支关系) lines.push(`| 地支关系 | ${en.地支关系.map(r => `${r.type}(${r.zhi.join('')},${r.pillars.join('')})`).join(';') || '无'} |`);
if (en.整柱) lines.push(`| 整柱关系 | ${en.整柱.map(r => `${r.pillar}柱:${r.verdict}`).join(';')} |`);
lines.push('');

// 紫微
const zw = chart.ziwei;
if (zw && zw.gongs) {
  lines.push('## 紫微十二宫');
  lines.push('');
  const mingIdx = zw.gongs.findIndex(g => g.gong === '命宫');
  const ZHI12 = ['子','丑','寅','卯','辰','巳','午','未','申','酉','戌','亥'];
  const shenGong = zw.gongs.find(g => g.dizhi === ZHI12[zw.shenGongIndex]);
  lines.push(`- 五行局:${zw.wuXingJu ? zw.wuXingJu.name : '-'} | 命宫:${mingIdx >= 0 ? zw.gongs[mingIdx].gong : '-'} | 身宫所在:${shenGong ? shenGong.gong + '(' + shenGong.tiangan + shenGong.dizhi + ')' : '-'}`);
  lines.push('');
  lines.push('| 宫位 | 干支 | 主星 | 辅星 | 四化 | 大限 |');
  lines.push('|---|---|---|---|---|---|');
  for (const g2 of zw.gongs) {
    const si = (g2.sihua || []).map(s => `${s.star}${s.hua}`).join('、') || '-';
    const dx = g2.daXian ? `${g2.daXian.startAge}-${g2.daXian.endAge}岁` : '-';
    lines.push(`| ${g2.gong} | ${g2.tiangan}${g2.dizhi} | ${g2.mainStars.join('、') || '-'} | ${g2.auxStars.join('、') || '-'} | ${si} | ${dx} |`);
  }
  lines.push('');
}
console.log(lines.join('\n'));
