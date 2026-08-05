import { useCallback, useRef, useState } from "react";

import { streamChat } from "@/api/chat";
import type { UiMessage } from "@/types";

let seq = 0;
const uid = () => `m_${Date.now()}_${seq++}`;

export interface ChatStream {
  messages: UiMessage[];
  loaded: boolean;
  sending: boolean;
  send: (text: string) => void;
  /** 初始化历史消息（进入会话时加载） */
  loadHistory: (history: UiMessage[]) => void;
}

/**
 * 流式对话状态管理：SSE 事件（meta/delta/tool/done）→ UI 消息流。
 *
 * 关键设计：每条流式回复持有自己的消息 id，事件按 id 定位目标消息 ——
 * 多条流式响应并发时（前一条未完成就发下一条）不会串台。
 */
export function useChatStream(
  userId: string,
  sessionId: string,
): ChatStream {
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [sending, setSending] = useState(false);
  const closeRef = useRef<(() => void) | null>(null);
  const sendingRef = useRef(false);

  /** 按 id 精确定位消息（不依赖“最后一条”，并发流式安全） */
  const patchById = useCallback(
    (id: string, patch: (m: UiMessage) => Partial<UiMessage>) => {
      setMessages((prev) =>
        prev.map((m) => (m.id === id ? { ...m, ...patch(m) } : m)),
      );
    },
    [],
  );

  const send = useCallback(
    (text: string) => {
      const content = text.trim();
      if (!content || sendingRef.current) return;
      sendingRef.current = true;
      setSending(true);
      setLoaded(true);

      const now = Math.floor(Date.now() / 1000);
      const aiId = uid();
      setMessages((prev) => [
        ...prev,
        { id: uid(), role: "user", content, ts: now },
        { id: aiId, role: "assistant", content: "", streaming: true, ts: now },
      ]);

      closeRef.current = streamChat(
        { user_id: userId, session_id: sessionId, message: content },
        {
          onEvent: (ev) => {
            switch (ev.type) {
              case "meta":
                break; // 意图信息（暂不展示）
              case "tool":
                patchById(aiId, (m) => ({
                  toolNames: [...(m.toolNames ?? []), ev.tool],
                }));
                break;
              case "delta":
                patchById(aiId, (m) => ({ content: m.content + ev.content }));
                break;
              case "done":
                patchById(aiId, (m) => ({
                  content: ev.answer || m.content,
                  streaming: false,
                  toolNames: undefined,
                }));
                sendingRef.current = false;
                setSending(false);
                break;
              case "error":
                patchById(aiId, (m) => ({
                  streaming: false,
                  error: ev.message,
                }));
                sendingRef.current = false;
                setSending(false);
                break;
            }
          },
          onError: (msg) => {
            patchById(aiId, (m) => ({
              streaming: false,
              error: m.content ? undefined : `连接失败：${msg}`,
            }));
            sendingRef.current = false;
            setSending(false);
          },
          onClose: () => {
            sendingRef.current = false;
            setSending(false);
          },
        },
      );
    },
    [userId, sessionId, patchById],
  );

  const loadHistory = useCallback((history: UiMessage[]) => {
    setMessages(history);
    setLoaded(true);
  }, []);
  return { messages, loaded, sending, send, loadHistory };
}
