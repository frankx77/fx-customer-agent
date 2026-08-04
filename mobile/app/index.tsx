import { Redirect, useFocusEffect, useRouter } from "expo-router";
import { useCallback, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { createSession, listSessions } from "@/api/sessions";
import { SessionRow } from "@/components/SessionRow";
import { useAuth } from "@/context/AuthContext";
import type { Session } from "@/types";
import { font, radius, space, theme } from "@/theme";

/** 会话列表：极简头部（对话 / 用户）+ 会话行 + 新建按钮 */
export default function Index() {
  const { user, loading, signOut } = useAuth();
  const router = useRouter();
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loaded, setLoaded] = useState(false);

  // hooks 必须在所有条件 return 之前调用（React 规则）
  // 回到本页时刷新列表（新会话/新消息后标题与顺序会变）
  useFocusEffect(
    useCallback(() => {
      if (!user) return;
      listSessions(user.user_id)
        .then((r) => setSessions(r.sessions))
        .catch(() => {})
        .finally(() => setLoaded(true));
    }, [user]),
  );

  // 登录门控：未登录一律去登录页（含登出后回到本页的场景）
  if (loading) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator color={theme.textTertiary} />
      </View>
    );
  }
  if (!user) return <Redirect href="/login" />;

  const newChat = async () => {
    if (!user) return;
    const { session } = await createSession(user.user_id);
    router.push(`/chat/${session.session_id}`);
  };

  return (
    <SafeAreaView style={styles.safe} edges={["top"]}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>对 话</Text>
        <Pressable onPress={signOut} hitSlop={8}>
          <Text style={styles.headerUser}>{user?.username}</Text>
        </Pressable>
      </View>

      <FlatList
        data={sessions}
        keyExtractor={(s) => s.session_id}
        renderItem={({ item }) => (
          <Pressable
            onPress={() => router.push(`/chat/${item.session_id}`)}
            style={({ pressed }) => [pressed && styles.rowPressed]}
          >
            <SessionRow session={item} />
          </Pressable>
        )}
        contentContainerStyle={[styles.list, sessions.length === 0 && styles.listEmpty]}
        ItemSeparatorComponent={() => <View style={styles.sep} />}
        ListEmptyComponent={
          loaded ? (
            <View style={styles.empty}>
              <Text style={styles.emptyTitle}>还没有对话</Text>
              <Text style={styles.emptySub}>点击下方按钮，开始第一次对话</Text>
            </View>
          ) : null
        }
      />

      {/* 新建会话：黑色圆形 FAB */}
      <Pressable
        style={({ pressed }) => [styles.fab, pressed && styles.fabPressed]}
        onPress={newChat}
        hitSlop={12}
      >
        <Text style={styles.fabIcon}>＋</Text>
      </Pressable>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: theme.bg,
  },
  loading: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: theme.bg,
  },
  header: {
    flexDirection: "row",
    alignItems: "baseline",
    justifyContent: "space-between",
    paddingHorizontal: space.lg,
    paddingTop: space.lg,
    paddingBottom: space.md,
  },
  headerTitle: {
    ...font.title,
    color: theme.text,
    fontSize: 24,
  },
  headerUser: {
    ...font.caption,
    color: theme.textSecondary,
  },
  list: {
    paddingHorizontal: space.md,
  },
  listEmpty: {
    flexGrow: 1,
    justifyContent: "center",
  },
  sep: {
    height: 0,
  },
  rowPressed: {
    opacity: 0.6,
  },
  empty: {
    alignItems: "center",
    gap: space.sm,
  },
  emptyTitle: {
    ...font.body,
    color: theme.textSecondary,
  },
  emptySub: {
    ...font.caption,
    color: theme.textTertiary,
  },
  fab: {
    position: "absolute",
    right: space.lg,
    bottom: space.xl,
    width: 52,
    height: 52,
    borderRadius: radius.pill,
    backgroundColor: theme.accent,
    alignItems: "center",
    justifyContent: "center",
  },
  fabPressed: {
    opacity: 0.85,
  },
  fabIcon: {
    color: theme.accentText,
    fontSize: 22,
    lineHeight: 26,
    fontWeight: "300",
  },
});
