import { api } from "./http";
import type { User } from "@/types";

/** 展示型登录：昵称 → user_id（无认证） */
export function login(username: string): Promise<User> {
  return api<User>("/login", {
    method: "POST",
    body: JSON.stringify({ username }),
  });
}
