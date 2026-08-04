/**
 * 设计系统 —— 极简主义 / 高级感
 *
 * 原则：
 *  1. 大留白 + 克制的内容密度
 *  2. 单一强调色（黑），无彩色噪声
 *  3. 细分割线代替重阴影
 *  4. 文字靠字重与字距区分层级，不用多种颜色
 */
export const theme = {
  // 色板（暖白底 + 墨黑 + 灰阶）
  bg: "#FAFAF8", // 页面底色（暖白）
  surface: "#FFFFFF", // 卡片 / 输入区
  text: "#1A1A1A", // 主文字（墨黑）
  textSecondary: "#8A8A8E", // 次级文字
  textTertiary: "#B9B9B6", // 弱提示（占位符等）
  border: "#EAE9E4", // 细分割线
  accent: "#1A1A1A", // 强调色（黑，高级感）
  accentText: "#FFFFFF", // 强调色上的文字
  bubbleUser: "#1A1A1A", // 用户气泡（黑）
  bubbleAssistant: "#F1F0EC", // AI 气泡（暖灰）
  danger: "#C0392B",
} as const;

/** 间距节奏（4pt 网格） */
export const space = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
} as const;

/** 圆角 */
export const radius = {
  sm: 8,
  md: 14,
  lg: 20,
  pill: 999,
} as const;

/** 排版 */
export const font = {
  /** 大标题：字重轻 + 宽字距 = 高级感 */
  title: { fontSize: 26, fontWeight: "500" as const, letterSpacing: 3 },
  subtitle: { fontSize: 13, fontWeight: "400" as const, letterSpacing: 1.5 },
  body: { fontSize: 15, lineHeight: 23 },
  caption: { fontSize: 12, letterSpacing: 0.5 },
};
