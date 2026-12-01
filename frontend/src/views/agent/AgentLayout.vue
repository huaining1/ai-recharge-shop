<template>
  <div class="min-h-screen bg-slate-100">
    <header class="sticky top-0 z-30 border-b border-slate-200 bg-white">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div class="flex flex-wrap items-center gap-4 sm:gap-6">
          <div>
            <span class="text-base font-bold text-slate-900">代理分销工作台</span>
            <span v-if="profile" class="ml-2 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
              {{ profile.shop_name }}
            </span>
          </div>

          <nav class="flex items-center gap-1.5">
            <router-link
              to="/agent/orders"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-emerald-50 text-emerald-700"
            >
              我的订单与收益
            </router-link>
            <router-link
              to="/agent/products"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-emerald-50 text-emerald-700"
            >
              商品自由定价
            </router-link>
            <router-link
              to="/agent/settings"
              class="rounded-lg px-3 py-1.5 text-sm font-medium transition"
              active-class="bg-emerald-50 text-emerald-700"
            >
              收款码与余额
            </router-link>
          </nav>
        </div>

        <div class="flex flex-wrap items-center gap-2 text-xs">
          <button
            v-if="profile"
            type="button"
            class="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 font-medium text-emerald-700 hover:bg-emerald-100"
            @click="copyShopLink"
          >
            {{ copied ? "已复制推广链接" : "复制我的分站链接" }}
          </button>
          <router-link
            v-if="profile"
            :to="`/s/${profile.slug}`"
            class="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-600 hover:bg-slate-50"
          >
            打开我的分站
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
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { AGENT_TOKEN_KEY, apiClient } from "../../api/client";
import { copyText } from "../../utils/orderStorage";

const router = useRouter();
const profile = ref(null);
const copied = ref(false);

async function copyShopLink() {
  if (!profile.value) return;
  const url = `${window.location.origin}/s/${profile.value.slug}`;
  const ok = await copyText(url);
  if (ok) {
    copied.value = true;
    setTimeout(() => {
      copied.value = false;
    }, 2000);
  }
}

function logout() {
  localStorage.removeItem(AGENT_TOKEN_KEY);
  router.replace("/agent/login");
}

onMounted(async () => {
  try {
    const { data } = await apiClient.get("/agent/profile");
    profile.value = data;
  } catch {
    // 若账户已被禁用或凭证失效，由响应拦截器或子页面提示
  }
});
</script>
