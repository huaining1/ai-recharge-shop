<template>
  <div class="min-h-screen bg-slate-100">
    <header class="sticky top-0 z-30 border-b border-slate-200 bg-white">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div class="flex items-center gap-6">
          <span class="text-base font-bold text-slate-900">卡网商家工作台</span>

          <nav class="flex items-center gap-1.5">
            <router-link
              to="/admin/orders"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-indigo-50 text-indigo-700"
            >
              订单排队台
            </router-link>
            <router-link
              to="/admin/products"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-indigo-50 text-indigo-700"
            >
              商品管理
            </router-link>
            <router-link
              to="/admin/agents"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-indigo-50 text-indigo-700"
            >
              代理管理
            </router-link>
            <router-link
              to="/admin/settings"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-indigo-50 text-indigo-700"
            >
              店铺与微信推送
            </router-link>
          </nav>
        </div>

        <div class="flex items-center gap-3 text-xs">
          <router-link to="/" class="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-600 hover:bg-slate-50">
            打开客户前台
          </router-link>
          <button
            type="button"
            class="rounded-lg bg-slate-100 px-3 py-1.5 font-medium text-slate-600 hover:bg-rose-50 hover:text-rose-600"
            @click="logout"
          >
            退出登录
          </button>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-6xl px-4 py-6">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { useRouter } from "vue-router";
import { ADMIN_TOKEN_KEY } from "../../api/client";

const router = useRouter();

function logout() {
  localStorage.removeItem(ADMIN_TOKEN_KEY);
  router.replace("/admin/login");
}
</script>
