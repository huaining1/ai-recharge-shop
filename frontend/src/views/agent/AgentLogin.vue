<template>
  <div class="flex min-h-screen items-center justify-center bg-slate-100 px-4">
    <div class="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
      <div class="text-center">
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-600 text-white">
          <Store class="h-6 w-6" />
        </div>
        <h1 class="mt-3 text-xl font-bold text-slate-900">代理工作台登录</h1>
        <p class="mt-1 text-xs text-slate-500">管理您的专属分站售价、收款码、订单进度与收益</p>
      </div>

      <form class="mt-6 space-y-4" @submit.prevent="handleLogin">
        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">代理账号</label>
          <input
            v-model="username"
            type="text"
            required
            autocomplete="username"
            class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-100"
          />
        </div>

        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">登录密码</label>
          <div class="relative">
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              required
              autocomplete="current-password"
              class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 pr-10 text-sm outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-100"
            />
            <button
              type="button"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" class="h-4 w-4" />
              <Eye v-else class="h-4 w-4" />
            </button>
          </div>
        </div>

        <p v-if="errorMsg" class="rounded-lg bg-rose-50 px-3 py-2 text-xs font-medium text-rose-600">
          {{ errorMsg }}
        </p>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-xl bg-emerald-600 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-60"
        >
          {{ loading ? "登录中..." : "登录代理后台" }}
        </button>
      </form>

      <div class="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-500">
        <router-link to="/" class="hover:text-emerald-600">← 返回卡网首页</router-link>
        <router-link to="/agent/register" class="font-medium text-emerald-600 hover:underline">申请成为代理</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Eye, EyeOff, Store } from "lucide-vue-next";
import { AGENT_TOKEN_KEY, apiClient, extractErrorMessage } from "../../api/client";

const route = useRoute();
const router = useRouter();

const username = ref("");
const password = ref("");
const showPassword = ref(false);
const loading = ref(false);
const errorMsg = ref("");

async function handleLogin() {
  errorMsg.value = "";
  loading.value = true;
  try {
    const { data } = await apiClient.post("/agent/login", {
      username: username.value.trim(),
      password: password.value,
    });
    localStorage.setItem(AGENT_TOKEN_KEY, data.access_token);
    const target = String(route.query.redirect || "/agent/orders");
    router.replace(target);
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, "登录失败，请检查账号密码或审核状态");
  } finally {
    loading.value = false;
  }
}
</script>
