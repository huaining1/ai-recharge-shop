import { createRouter, createWebHistory } from "vue-router";
import { ADMIN_TOKEN_KEY } from "../api/client";

import HomeView from "../views/HomeView.vue";
import CheckoutView from "../views/CheckoutView.vue";
import OrderStatusView from "../views/OrderStatusView.vue";
import AdminLogin from "../views/admin/AdminLogin.vue";
import AdminLayout from "../views/admin/AdminLayout.vue";
import OrderQueue from "../views/admin/OrderQueue.vue";
import ProductManage from "../views/admin/ProductManage.vue";
import ShopSettings from "../views/admin/ShopSettings.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "home", component: HomeView },
    { path: "/checkout/:id", name: "checkout", component: CheckoutView },
    { path: "/track", name: "track", component: OrderStatusView },
    { path: "/admin/login", name: "admin-login", component: AdminLogin },
    {
      path: "/admin",
      component: AdminLayout,
      meta: { requiresAdmin: true },
      children: [
        { path: "", redirect: "/admin/orders" },
        { path: "orders", name: "admin-orders", component: OrderQueue },
        { path: "products", name: "admin-products", component: ProductManage },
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
  return true;
});

export default router;
