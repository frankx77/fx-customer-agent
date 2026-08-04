import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import Markdown from "react-native-markdown-display";

import { markdownStyles, plainBubbleText } from "./markdownStyles";
import type { UiMessage } from "@/types";
import { messageTime } from "@/utils/time";
import { font, radius, space, theme } from "@/theme";

/**
 * 消息气泡：
 *  用户 → 墨黑圆角气泡，右对齐（无阴影，靠颜色对比出层级），纯文本
 *  助手 → 暖灰气泡，左对齐；完成态 Markdown 渲染，流式态纯文本（避免未闭合语法闪烁）
 *  工具调用 → 气泡上方小字实时提示
 */
export function MessageBubble({ message }: { message: UiMessage }) {
  const isUser = message.role === "user";
  const tools = message.toolNames ?? [];
  const done = !message.streaming;

  return (
    <View style={[styles.wrap, isUser ? styles.wrapUser : styles.wrapAssistant]}>
      {isUser ? null : tools.length > 0 ? (
        <Text style={styles.toolHint} numberOfLines={1}>
          {tools.length === 1 ? `正在调用 ${tools[0]} …` : `正在调用 ${tools.length} 个工具 …`}
        </Text>
      ) : null}

      {message.error ? (
        <Text style={styles.error}>{message.error}</Text>
      ) : isUser || !done ? (
        <Text style={[styles.bubbleText, isUser ? styles.bubbleUser : styles.bubbleAssistant]}>
          {message.content || (message.streaming ? "" : "…")}
          {message.streaming && !message.content ? (
            <ActivityIndicator size="small" color={theme.textTertiary} style={styles.loading} />
          ) : null}
        </Text>
      ) : (
        <View style={[styles.bubble, styles.bubbleAssistant]}>
          <Markdown style={markdownStyles}>{message.content}</Markdown>
        </View>
      )}

      <Text style={styles.time}>{messageTime(message.ts)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    maxWidth: "86%",
    marginBottom: space.md,
    gap: space.xs,
  },
  wrapUser: {
    alignSelf: "flex-end",
    alignItems: "flex-end",
  },
  wrapAssistant: {
    alignSelf: "flex-start",
    alignItems: "flex-start",
  },
  bubble: {
    paddingVertical: space.sm + 2,
    paddingHorizontal: space.md,
    borderRadius: radius.lg,
    borderBottomLeftRadius: radius.sm,
  },
  bubbleText: {
    ...plainBubbleText,
    paddingVertical: space.sm + 2,
    paddingHorizontal: space.md,
  },
  bubbleUser: {
    backgroundColor: theme.bubbleUser,
    color: theme.accentText,
    borderRadius: radius.lg,
    borderBottomRightRadius: radius.sm,
  },
  bubbleAssistant: {
    backgroundColor: theme.bubbleAssistant,
    borderRadius: radius.lg,
    borderBottomLeftRadius: radius.sm,
  },
  error: {
    ...font.caption,
    color: theme.danger,
    paddingVertical: space.sm,
  },
  toolHint: {
    ...font.caption,
    fontSize: 11,
    color: theme.textTertiary,
    marginBottom: space.xs,
    letterSpacing: 0.5,
  },
  time: {
    ...font.caption,
    fontSize: 10,
    color: theme.textTertiary,
  },
  loading: {
    marginVertical: space.sm,
  },
});
