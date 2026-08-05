import { Redirect } from "expo-router";
import { useState } from "react";
import {
  ActivityIndicator,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { useAuth } from "@/context/AuthContext";
import { font, radius, space, theme } from "@/theme";

/** 登录页：极简展示型（无认证）。昵称 → 固定 user_id，同昵称再进回到同一用户。 */
export default function Login() {
  const { user, loading, signIn } = useAuth();
  const [username, setUsername] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 已登录直接进会话列表
  if (!loading && user) return <Redirect href="/" />;

  const submit = async () => {
    const name = username.trim();
    if (!name || busy) return;
    Keyboard.dismiss();
    setBusy(true);
    setError(null);
    try {
      await signIn(name);
      // 成功后 user 变化，上方 Redirect 自动跳转
    } catch (e) {
      setError(e instanceof Error ? e.message : "登录失败，请检查网络");
    } finally {
      setBusy(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.flex}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      {/* 注意：不要用 TouchableWithoutFeedback 包容器做键盘收起——
          点击输入框时事件冒泡会触发 onPress → Keyboard.dismiss()，
          导致输入框刚聚焦就立即失焦（焦点丢失 bug） */}
      <View style={styles.container}>
        {/* 品牌区：细字重 + 宽字距 */}
        <View style={styles.brand}>
          <Text style={styles.brandTitle}>客服助手</Text>
          <Text style={styles.brandCaption}>C U S T O M E R · A I</Text>
        </View>

        {/* 输入区 */}
        <View style={styles.form}>
          <TextInput
            style={styles.input}
            placeholder="输入昵称，开始对话"
            placeholderTextColor={theme.textTertiary}
            value={username}
            onChangeText={setUsername}
            onSubmitEditing={submit}
            returnKeyType="go"
            autoFocus
            maxLength={20}
          />
          {error ? <Text style={styles.error}>{error}</Text> : null}

          <Pressable
            style={({ pressed }) => [
              styles.button,
              (busy || !username.trim()) && styles.buttonDisabled,
              pressed && styles.buttonPressed,
            ]}
            onPress={submit}
            disabled={busy || !username.trim()}
          >
            {busy ? (
              <ActivityIndicator color={theme.accentText} size="small" />
            ) : (
              <Text style={styles.buttonText}>进 入</Text>
            )}
          </Pressable>
        </View>

        <Text style={styles.footnote}>无认证 · 仅供演示</Text>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  container: {
    flex: 1,
    backgroundColor: theme.bg,
    paddingHorizontal: space.xl,
    justifyContent: "center",
    alignItems: "stretch",
  },
  brand: {
    alignItems: "center",
    marginBottom: space.xxl * 1.6,
  },
  brandTitle: {
    ...font.title,
    fontSize: 30,
    color: theme.text,
    marginBottom: space.md,
  },
  brandCaption: {
    ...font.subtitle,
    color: theme.textTertiary,
  },
  form: {
    gap: space.lg,
  },
  input: {
    ...font.body,
    color: theme.text,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.border,
    paddingVertical: space.md,
    paddingHorizontal: space.xs,
    backgroundColor: "transparent",
  },
  error: {
    ...font.caption,
    color: theme.danger,
    marginTop: -space.sm,
  },
  button: {
    backgroundColor: theme.accent,
    borderRadius: radius.pill,
    paddingVertical: space.md,
    alignItems: "center",
    marginTop: space.sm,
  },
  buttonDisabled: {
    opacity: 0.35,
  },
  buttonPressed: {
    opacity: 0.85,
  },
  buttonText: {
    ...font.body,
    color: theme.accentText,
    letterSpacing: 6,
    fontWeight: "500",
  },
  footnote: {
    ...font.caption,
    color: theme.textTertiary,
    textAlign: "center",
    marginTop: space.xxl,
    letterSpacing: 2,
  },
});
