import EventSource from "react-native-sse";

import { BASE_URL } from "./http";
import type { SseEvent } from "@/types";

export interface StreamHandlers {
  /** 每收到一个 SSE 事件（meta/tool/delta/done） */
  onEvent: (ev: SseEvent) => void;
  /** 连接错误（网络 / 服务端 error 事件） */
  onError: (message: string) => void;
  /** 连接关闭（done 后服务端正常关闭） */
  onClose: () => void;
}

/**
 * POST /chat/stream 的 SSE 客户端（react-native-sse，底层 XHR，Expo Go/Web 通用）。
 * 返回关闭函数：组件卸载 / 切换会话时调用。
 *
 * 注意：react-native-sse 默认 pollingInterval=5000 —— 连接关闭后 5 秒会自动
 * 重新 POST 同一请求，导致服务端重复跑 LLM（"不输入也反复回复"）。
 * 因此：① pollingInterval 设为 0 禁用轮询；② 收到 done/error 后主动 close()。
 */
export function streamChat(
  payload: { user_id: string; session_id: string; message: string },
  handlers: StreamHandlers,
): () => void {
  const es = new EventSource(`${BASE_URL}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    pollingInterval: 0, // 禁用自动重连（done 后服务端关闭连接，无需再连）
  });

  es.addEventListener("message", (event) => {
    if (!event.data) return;
    try {
      const ev = JSON.parse(event.data) as SseEvent;
      if (ev.type === "error") {
        handlers.onError(ev.message);
        es.close(); // 结束事件，主动关闭，防止轮询重连
      } else {
        handlers.onEvent(ev);
        if (ev.type === "done") {
          es.close(); // 流已完整结束，主动关闭，防止轮询重连
        }
      }
    } catch {
      handlers.onError("无法解析服务端事件");
    }
  });

  es.addEventListener("error", (event) => {
    // react-native-sse 的错误事件：连接失败 / 非 2xx / 超时（TimeoutEvent 无 message）
    const message = "message" in event ? (event as { message: string }).message : "连接中断";
    handlers.onError(message);
  });

  es.addEventListener("close", () => {
    handlers.onClose();
  });

  return () => es.close();
}
