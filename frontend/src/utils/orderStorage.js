const RECENT_ORDERS_KEY = "ai_shop_recent_orders";

export function getRecentOrders() {
  try {
    const raw = localStorage.getItem(RECENT_ORDERS_KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

export function saveRecentOrder(order) {
  const existing = getRecentOrders().filter((item) => item.order_no !== order.order_no);
  const next = [
    {
      order_no: order.order_no,
      query_token: order.query_token,
      product_name: order.product_name,
      total_price_yuan: order.total_price_yuan,
      created_at: order.created_at,
    },
    ...existing,
  ].slice(0, 8);
  localStorage.setItem(RECENT_ORDERS_KEY, JSON.stringify(next));
}

export function copyText(text) {
  if (!text) return Promise.resolve(false);
  if (navigator.clipboard?.writeText) {
    return navigator.clipboard.writeText(text).then(() => true).catch(() => false);
  }
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(textarea);
  return Promise.resolve(ok);
}

export function formatLocalTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}
