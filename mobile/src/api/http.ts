import Constants from "expo-constants";

/**
 * 解析后端 Base URL（优先级从高到低）：
 *  1. EXPO_PUBLIC_API_URL 环境变量（生产/部署时固定公网地址）
 *  2. Expo dev server 的 hostUri（Expo Go 真机调试：取局域网 IP + 后端端口 8765）
 *  3. 兜底本机 127.0.0.1（Expo Web 开发）
 */
export function resolveBaseUrl(): string {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL;
  if (fromEnv) return fromEnv.replace(/\/$/, "");

  const hostUri = Constants.expoConfig?.hostUri;
  if (hostUri) {
    const host = hostUri.split(":")[0];
    return `http://${host}:8765`;
  }
  return "http://127.0.0.1:8765";
}

export const BASE_URL = resolveBaseUrl();

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${await res.text().catch(() => "")}`);
  }
  return (await res.json()) as T;
}
