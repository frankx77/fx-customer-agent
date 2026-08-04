import { useState } from "react";
import { Pressable, StyleSheet, TextInput, View } from "react-native";

import { font, radius, space, theme } from "@/theme";

interface Props {
  onSend: (text: string) => void;
  disabled?: boolean;
}

/** 输入栏：细分割线 + 圆角输入 + 黑色圆形发送钮（极简） */
export function ChatInput({ onSend, disabled }: Props) {
  const [text, setText] = useState("");

  const canSend = text.trim().length > 0 && !disabled;

  const submit = () => {
    if (!canSend) return;
    onSend(text.trim());
    setText("");
  };

  return (
    <View style={styles.bar}>
      <TextInput
        style={styles.input}
        value={text}
        onChangeText={setText}
        placeholder="输入消息…"
        placeholderTextColor={theme.textTertiary}
        multiline
        maxLength={2000}
        onSubmitEditing={submit}
        returnKeyType="send"
      />
      <Pressable
        style={({ pressed }) => [styles.send, !canSend && styles.sendDisabled, pressed && canSend && styles.sendPressed]}
        onPress={submit}
        disabled={!canSend}
        hitSlop={8}
      >
        <View style={styles.arrow} />
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: space.sm,
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: theme.border,
    backgroundColor: theme.bg,
  },
  input: {
    ...font.body,
    flex: 1,
    color: theme.text,
    backgroundColor: theme.surface,
    borderRadius: radius.lg,
    paddingHorizontal: space.md,
    paddingTop: 10,
    paddingBottom: 10,
    maxHeight: 120,
    minHeight: 40,
  },
  send: {
    width: 40,
    height: 40,
    borderRadius: radius.pill,
    backgroundColor: theme.accent,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 0,
  },
  sendDisabled: {
    opacity: 0.3,
  },
  sendPressed: {
    opacity: 0.8,
  },
  arrow: {
    width: 10,
    height: 10,
    borderTopWidth: 1.6,
    borderLeftWidth: 1.6,
    borderColor: theme.accentText,
    transform: [{ rotate: "45deg" }, { translateY: 2 }],
  },
});
