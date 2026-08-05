import { StyleSheet } from "react-native";
import { font, radius, theme } from "@/theme";

/**
 * Markdown 渲染样式 —— 延续极简高级感：
 * 无边框无阴影、段落紧凑、代码用浅灰底、链接黑色下划线。
 * 供 react-native-markdown-display 的 style 属性使用。
 */
export const markdownStyles = {
  body: {
    ...font.body,
    color: theme.text,
  },
  paragraph: {
    marginTop: 0,
    marginBottom: 6,
  },
  heading1: {
    ...font.body,
    fontSize: 17,
    fontWeight: "600" as const,
    marginTop: 8,
    marginBottom: 4,
  },
  heading2: {
    ...font.body,
    fontSize: 16,
    fontWeight: "600" as const,
    marginTop: 8,
    marginBottom: 4,
  },
  heading3: {
    ...font.body,
    fontWeight: "600" as const,
    marginTop: 6,
    marginBottom: 2,
  },
  strong: {
    fontWeight: "600" as const,
  },
  em: {
    fontStyle: "italic" as const,
  },
  link: {
    color: theme.text,
    textDecorationLine: "underline" as const,
  },
  list_item: {
    marginVertical: 1,
  },
  bullet_list_icon: {
    marginTop: 0,
    marginRight: 6,
  },
  ordered_list_icon: {
    marginTop: 0,
    marginRight: 6,
  },
  code_inline: {
    backgroundColor: "#E9E8E4",
    borderRadius: radius.sm,
    paddingHorizontal: 4,
    paddingVertical: 1,
    fontFamily: "monospace",
    fontSize: 13,
  },
  code_block: {
    backgroundColor: "#F1F0EC",
    borderRadius: radius.md,
    padding: 10,
    marginVertical: 6,
    fontFamily: "monospace",
    fontSize: 13,
  },
  fence: {
    backgroundColor: "#F1F0EC",
    borderRadius: radius.md,
    padding: 10,
    marginVertical: 6,
  },
  blockquote: {
    borderLeftWidth: 2,
    borderLeftColor: theme.border,
    paddingLeft: 10,
    marginVertical: 4,
    opacity: 0.85,
  },
  hr: {
    backgroundColor: theme.border,
    height: StyleSheet.hairlineWidth,
    marginVertical: 8,
  },
} as const;

/** 流式中的纯文本样式（完成态切换为 Markdown） */
export const plainBubbleText = {
  ...font.body,
  color: theme.text,
};
