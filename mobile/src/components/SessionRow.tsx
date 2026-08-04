import { StyleSheet, Text, View } from "react-native";

import type { Session } from "@/types";
import { relativeTime } from "@/utils/time";
import { font, space, theme } from "@/theme";

/** 会话列表行：标题 + 相对时间，hairline 分割，整行可点（Pressable 由父级包） */
export function SessionRow({ session }: { session: Session }) {
  return (
    <View style={styles.row}>
      <Text style={styles.title} numberOfLines={1}>
        {session.title}
      </Text>
      <Text style={styles.time}>{relativeTime(session.updated_at)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: space.lg,
    paddingHorizontal: space.md,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: theme.border,
  },
  title: {
    ...font.body,
    color: theme.text,
    flex: 1,
    marginRight: space.md,
  },
  time: {
    ...font.caption,
    color: theme.textTertiary,
  },
});
