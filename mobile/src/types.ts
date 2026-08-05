/** 与后端 API 对齐的 TS 类型（docs/api.md） */

/** 用户（展示型登录，无认证） */
export interface User {
  user_id: string;
  username: string;
}

/** 会话 */
export interface Session {
  session_id: string;
  user_id: string;
  title: string;
  created_at: number;
  updated_at: number;
  message_count: number;
}

/** 会话内消息 */
export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  ts: number;
  intent?: string;
}

/** 本地渲染态消息（流式增量累积中） */
export interface UiMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  /** 该消息是否仍在流式生成中 */
  streaming?: boolean;
  /** 工具调用提示（流式过程中展示） */
  toolNames?: string[];
  error?: string;
  ts: number;
}

/** SSE 事件（/chat/stream） */
export type SseEvent =
  | { type: "meta"; intent: string; reason: string }
  | { type: "tool"; tool: string; args: Record<string, unknown>; result_preview: string }
  | { type: "delta"; content: string }
  | {
      type: "done";
      answer: string;
      tools_used: Array<{ tool: string }>;
      intent: string;
      reason: string;
      retrieved?: number;
      token_truncated?: boolean;
    }
  | { type: "error"; message: string };
