/* ============================================================================
 * 节点图标映射  node-icons.js
 * ----------------------------------------------------------------------------
 * 把「节点中文名」映射到 assets/nodes/<slug>.png。
 * 图标来自路标同款资源（themes/blackstream/directory/nodes/*.png），
 * 已按 sprite 坐标切成单图并缩放到最大边 96px，本地存放，不引外链。
 *
 * 没有图标的 5 类（补给品 / 安全屋 / 休闲娱乐 / 林间空地 / 流窜“居民”）
 * 在它那边也不是可放置节点，界面上退回文字色点。
 * 「空」不是节点，是擦除笔，同样没有图标。
 * ==========================================================================*/
window.NODE_ICON = {
  "作战": "combat",
  "紧急作战": "emergency-combat",
  "险路恶敌": "danger-enemy",
  "险路小径": "danger-path",
  "险路尽头": "danger-end",
  "不期而遇": "encounter",
  "得偿所愿": "wish",
  "失与得": "gain-loss",
  "先行一步": "first-step",
  "狭路相逢": "narrow-meet",
  "羽瞰点": "overlook",
  "曲折密道": "winding-path",
  "诡意行商": "rogue-trader",
  "秘境行商": "secret-trader",
  "安全的角落": "safe-corner",
  "应急助力": "emergency-aid",
  "居民据点": "settlement",
  "误入奇境": "wrong-turn",
  "命运所指": "fate-choice",
  "理想源": "ideal-source",
  "起点": "start",
  "未知的凶戾": "unknown-ferocity",
  "未知的诡秘": "unknown-mystery"
};
