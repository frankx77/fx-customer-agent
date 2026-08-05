import { useLocalSearchParams, useRouter } from "expo-router";
import { useEffect, useRef, useState } from "react";
import {
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  StyleSheet,
  Text,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { sessionMessages } from "@/api/sessions";
import { ChatInput } from "@/components/ChatInput";
import { MessageBubble } from "@/components/MessageBubble";
import { useAuth } from "@/context/AuthContext";
import { useChatStream } from "@/hooks/useChatStream";
import type { UiMessage } from "@/types";
import { font, space, theme } from "@/theme";

/** 聊天页：历史加载 → 消息流（inverted FlatList）→ SSE 流式发送 */
export default function ChatScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const sessionId = id!;
  const router = useRouter();
  const { user } = useAuth();
  const [loadedHistory, setLoadedHistory] = useState(false);

  const { messages, sending, send, loadHistory } = useChatStream(
    user?.user_id ?? "",
    sessionId,
  );

  // 自动滚动跟随：内容尺寸变化（历史加载/新消息/流式增长）时，
  // 若用户在底部附近则滚到底部；用户上滑回看历史时不打扰。
  const listRef = useRef<FlatList<UiMessage>>(null);
  const nearBottomRef = useRef(true);
  const scrollToBottom = () => {
    if (nearBottomRef.current) {
      listRef.current?.scrollToEnd({ animated: false });
    }
  };

  // 加载历史（仅首次进入；流式期间不再覆盖本地累积的消息）
  useEffect(() => {
    if (!user || loadedHistory) return;
    let cancelled = false;
    sessionMessages(sessionId)
      .then((r) => {
        if (cancelled) return;
        // id 必须唯一：仅用 ts+role 会同秒冲突（重复请求同秒落库 → FlatList key 重复 → 渲染异常）
        loadHistory(
          r.messages.map(
            (m, i): UiMessage => ({
              id: `h_${m.ts}_${m.role}_${i}`,
              role: m.role,
              content: m.content,
              ts: m.ts,
            }),
          ),
        );
      })
      .catch(() => {})
      .finally(() => setLoadedHistory(true));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, sessionId]);

  // 返回：无栈可退（如刷新后直接进聊天页）则回会话列表
  const goBack = () => {
    if (router.canGoBack()) router.back();
    else router.replace("/");
  };

  return (
    <SafeAreaView style={styles.safe} edges={["top", "bottom"]}>
      <View style={styles.header}>
        <Pressable onPress={goBack} hitSlop={12} style={styles.back}>
          <Text style={styles.backIcon}>‹</Text>
        </Pressable>
        <Text style={styles.headerTitle} numberOfLines={1}>
          对 话
        </Text>
        <View style={styles.back} />
      </View>

      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        keyboardVerticalOffset={0}
      >
        <FlatList
          ref={listRef}
          data={messages}
          keyExtractor={(m) => m.id}
          renderItem={({ item }) => <MessageBubble message={item} />}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            loadedHistory ? (
              <View style={styles.empty}>
                <Text style={styles.emptyText}>开始新的对话</Text>
              </View>
            ) : null
          }
          onScroll={(e) => {
            const { contentOffset, contentSize, layoutMeasurement } = e.nativeEvent;
            // 距底部 60pt 内视为"在底部"，触发自动跟随
            nearBottomRef.current =
              contentOffset.y + layoutMeasurement.height >= contentSize.height - 60;
          }}
          onContentSizeChange={scrollToBottom}
          scrollEventThrottle={100}
          keyboardDismissMode="interactive"
        />
        <ChatInput onSend={send} disabled={sending} />
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: theme.bg,
  },
  flex: { flex: 1 },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: space.md,
    paddingVertical: space.md,
  },
  back: {
    width: 40,
    height: 40,
    alignItems: "center",
    justifyContent: "center",
  },
  backIcon: {
    color: theme.text,
    fontSize: 34,
    lineHeight: 36,
    marginTop: -2,
    fontWeight: "300",
  },
  headerTitle: {
    ...font.title,
    fontSize: 18,
    color: theme.text,
  },
  list: {
    paddingHorizontal: space.md,
    paddingVertical: space.md,
    flexGrow: 1,
  },
  empty: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  emptyText: {
    ...font.caption,
    color: theme.textTertiary,
    letterSpacing: 2,
  },
});
