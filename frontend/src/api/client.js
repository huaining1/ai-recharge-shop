import axios from "axios";

export const ADMIN_TOKEN_KEY = "ai_shop_admin_token";
export const AGENT_TOKEN_KEY = "ai_shop_agent_token";

export const apiClient = axios.create({
  baseURL: "/api",
  timeout: 20000,
});

apiClient.interceptors.request.use((config) => {
  // 根据请求路径自动注入总站管理员或代理的 Bearer Token
  if (config.url?.startsWith("/admin")) {
    const adminToken = localStorage.getItem(ADMIN_TOKEN_KEY);
    if (adminToken) config.headers.Authorization = `Bearer ${adminToken}`;
  } else if (config.url?.startsWith("/agent")) {
    const agentToken = localStorage.getItem(AGENT_TOKEN_KEY);
    if (agentToken) config.headers.Authorization = `Bearer ${agentToken}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (resp) => resp,
  (error) => {
    const url = error.config?.url || "";
    const statusCode = error.response?.status;
    if (statusCode === 401 && url.startsWith("/admin") && !url.includes("/admin/login")) {
      localStorage.removeItem(ADMIN_TOKEN_KEY);
      if (window.location.pathname.startsWith("/admin") && window.location.pathname !== "/admin/login") {
        window.location.href = "/admin/login";
      }
    } else if (
      statusCode === 401 &&
      url.startsWith("/agent") &&
      !url.includes("/agent/login") &&
      !url.includes("/agent/register")
    ) {
      localStorage.removeItem(AGENT_TOKEN_KEY);
      if (
        window.location.pathname.startsWith("/agent") &&
        window.location.pathname !== "/agent/login" &&
        window.location.pathname !== "/agent/register"
      ) {
        window.location.href = "/agent/login";
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err, fallback = "请求失败，请稍后重试") {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg;
  return err?.message || fallback;
}
