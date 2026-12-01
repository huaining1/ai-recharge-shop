import { createRouter, createWebHistory } from "vue-router";
import { ADMIN_TOKEN_KEY, AGENT_TOKEN_KEY } from "../api/client";

import HomeView from "../views/HomeView.vue";
import CheckoutView from "../views/CheckoutView.vue";
import OrderStatusView from "../views/OrderStatusView.vue";
import AdminLogin from "../views/admin/AdminLogin.vue";
import AdminLayout from "../views/admin/AdminLayout.vue";
import OrderQueue from "../views/admin/OrderQueue.vue";
import ProductManage from "../views/admin/ProductManage.vue";
import ShopSettings from "../views/admin/ShopSettings.vue";
import AgentManage from "../views/admin/AgentManage.vue";
import AgentRegister from "../views/agent/AgentRegister.vue";
import AgentLogin from "../views/agent/AgentLogin.vue";
import AgentLayout from "../views/agent/AgentLayout.vue";
import AgentOrders from "../views/agent/AgentOrders.vue";
import AgentProducts from "../views/agent/AgentProducts.vue";
import AgentSettings from "../views/agent/AgentSettings.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    // 总站直营前台
    { path: "/", name: "home", component: HomeView },
    { path: "/checkout/:id", name: "checkout", component: CheckoutView },
    { path: "/track", name: "track", component: OrderStatusView },

    // 代理专属分站前台（复用同一套下单与查单组件）
    { path: "/s/:slug", name: "agent-home", component: HomeView },
    { path: "/s/:slug/checkout/:id", name: "agent-checkout", component: CheckoutView },
    { path: "/s/:slug/track", name: "agent-track", component: OrderStatusView },

    // 代理注册、登录与工作台
    { path: "/agent/register", name: "agent-register", component: AgentRegister },
    { path: "/agent/login", name: "agent-login", component: AgentLogin },
    {
      path: "/agent",
      component: AgentLayout,
      meta: { requiresAgent: true },
      children: [
        { path: "", redirect: "/agent/orders" },
        { path: "orders", name: "agent-orders", component: AgentOrders },
        { path: "products", name: "agent-products", component: AgentProducts },
        { path: "settings", name: "agent-settings", component: AgentSettings },
      ],
    },

    // 总站管理后台
    { path: "/admin/login", name: "admin-login", component: AdminLogin },
    {
      path: "/admin",
      component: AdminLayout,
      meta: { requiresAdmin: true },
      children: [
        { path: "", redirect: "/admin/orders" },
        { path: "orders", name: "admin-orders", component: OrderQueue },
        { path: "products", name: "admin-products", component: ProductManage },
        { path: "agents", name: "admin-agents", component: AgentManage },
        { path: "settings", name: "admin-settings", component: ShopSettings },
      ],
    },
  ],
  scrollBehavior() {
    return { top: 0 };
  },
});

router.beforeEach((to) => {
  if (to.matched.some((r) => r.meta.requiresAdmin)) {
    const token = localStorage.getItem(ADMIN_TOKEN_KEY);
    if (!token) {
      return { path: "/admin/login", query: { redirect: to.fullPath } };
    }
  }
  if (to.matched.some((r) => r.meta.requiresAgent)) {
    const agentToken = localStorage.getItem(AGENT_TOKEN_KEY);
    if (!agentToken) {
      return { path: "/agent/login", query: { redirect: to.fullPath } };
    }
  }
  return true;
});

export default router;
