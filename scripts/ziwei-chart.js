#!/usr/bin/env node
/**
 * 紫微斗数本地排盘脚本
 * 内核:iztro(https://github.com/SylarLong/iztro) + lunar-javascript
 * 数据来源:ziwei-doushu 开源仓库(MIT,https://github.com/Renhuai123/ziwei-doushu)
 * 用法:
 *   node ziwei-chart.js "<公历生日 YYYY-M-D>" <时辰或小时> [分钟] [性别 男|女] [经纬度] [出生地]
 * 例:
 *   node ziwei-chart.js "1990-1-1" 14 30 男 "北京"        # 未时 14:30
 *   node ziwei-chart.js "1990-1-1" 未 0 男                # 时辰名
 * 输出:Markdown 盘面(十二宫/主辅星/亮度/四化/五行局/大限)+ JSON(加 --json)
 * 核验要求:排盘后必须与独立工具(问真/元亨利贞/文墨天机)交叉核验关键字段,一致才可解读。
 */
const { astro } = require('iztro');

const GENDER = { 男: 'male', 女: 'female', male: 'male', female: 'female' };
const TIME_INDEX = { 子: 0, 丑: 1, 寅: 2, 卯: 3, 辰: 4, 巳: 5, 午: 6, 未: 7, 申: 8, 酉: 9, 戌: 10, 亥: 11, 晚子: 12 };
const BRIGHT = { bright: '庙', normal: '平', dim: '陷' };
const SIHUA = { '禄': '禄', '权': '权', '科': '科', '忌': '忌' };

function toTimeIndex(v) {
  if (v === undefined) return undefined;
  if (TIME_INDEX[v] !== undefined) return TIME_INDEX[v];
  const n = parseInt(v, 10);
  if (isNaN(n)) throw new Error(`无法解析时辰:${v}(用 0-23 小时或子丑寅…时辰名)`);
  // 小时 → 时辰 index:23/0=子,2=丑,4=寅,…22=亥;iztro index:23-1=晚子,0=子
  if (n === 23) return 12;
  return Math.floor(((n + 1) % 24) / 2);
}

const args = process.argv.slice(2);
if (args.length < 2) {
  console.error('用法:node ziwei-chart.js "<公历生日>" <时辰/小时> [分钟] [男|女] [出生地] [--json]');
  process.exit(1);
}
const dateStr = args[0];
const timeIndex = toTimeIndex(args[1]);
const minute = args[2] ? parseInt(args[2], 10) || 0 : 0;
const gender = (args[3] || '男') === '女' ? '女' : '男'; // iztro 2.x 用中文字符串
const place = args[4] || '';
const wantJson = args.includes('--json');

if (timeIndex === undefined) {
  console.error('必须提供时辰(0-23 小时或子丑寅…时辰名)');
  process.exit(1);
}

// iztro 2.6 签名:bySolar(solarDate, timeIndex, gender, fixLeap, language) — 无 minute 参数
const chart = astro.bySolar(dateStr, timeIndex, gender, true, 'zh-CN');

if (wantJson) {
  console.log(JSON.stringify(chart, null, 2));
  process.exit(0);
}

// ── Markdown 盘面(iztro 2.6 结构) ──
const soulBranch = chart.earthlyBranchOfSoulPalace;
const bodyBranch = chart.earthlyBranchOfBodyPalace;
const ming = chart.palaces.find(p => p.earthlyBranch === soulBranch);
const shen = chart.palaces.find(p => p.earthlyBranch === bodyBranch);
const ZHI = ['子','丑','寅','卯','辰','巳','午','未','申','酉','戌','亥'];
const fmtStars = (stars) => (stars || [])
  .filter(s => s.type === 'major' || s.type === 'soft' || s.type === 'hard' || s.type === 'lucky' || s.type === 'unlucky')
  .map(s => `${s.name}${s.brightness ? '(' + s.brightness + ')' : ''}${s.mutagen ? '[' + s.mutagen + ']' : ''}`)
  .join('、') || '-';

const lines = [];
lines.push(`# 紫微斗数命盘(本地排盘 · iztro 内核)`);
lines.push('');
lines.push(`- 公历生日:${dateStr} ${['子','丑','寅','卯','辰','巳','午','未','申','酉','戌','亥'][timeIndex]}时(${timeIndex * 2}:00-${timeIndex * 2 + 2}:00)`);
lines.push(`- 性别:${args[3] || '男'} | 出生地:${place || '(未提供)'}`);
lines.push(`- 五行局:${chart.fiveElementsClass} | 命主星:${chart.soul} | 身主星:${chart.body}`);
lines.push(`- 命宫:${ming.name}(${ming.heavenlyStem}${ming.earthlyBranch}) | 身宫:${shen.name}(${shen.heavenlyStem}${shen.earthlyBranch})`);
lines.push('- 说明:本盘由本地脚本排定,解读前须与问真/元亨利贞/文墨天机交叉核验关键字段,一致后计算状态为 tool-verified。四化以 [禄/权/科/忌] 标注;大限四化按大限天干对照四化规则表。');
lines.push('');
lines.push('## 十二宫');
lines.push('');
lines.push('| 宫位 | 干支 | 主星(亮度/四化) | 辅星 | 大限(岁) |');
lines.push('|---|---|---|---|---|');
for (const p of chart.palaces) {
  const majors = (p.majorStars || []).map(s => `${s.name}${s.brightness ? '(' + s.brightness + ')' : ''}${s.mutagen ? '[' + s.mutagen + ']' : ''}`).join('、') || '-';
  const minors = [...(p.minorStars || []), ...(p.adjectiveStars || [])].map(s => `${s.name}${s.brightness ? '(' + s.brightness + ')' : ''}`).join('、') || '-';
  const dx = p.decadal ? `${p.decadal.range[0]}-${p.decadal.range[1]}岁` : '-';
  lines.push(`| ${p.name}${p.isBodyPalace ? '(身)' : ''} | ${p.heavenlyStem}${p.earthlyBranch} | ${majors} | ${minors} | ${dx} |`);
}
lines.push('');
console.log(lines.join('\n'));
