<template>
  <div class="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10">
    <div class="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
      <div class="text-center">
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white">
          <UserPlus class="h-6 w-6" />
        </div>
        <h1 class="mt-3 text-xl font-bold text-slate-900">申请成为分销代理</h1>
        <p class="mt-1 text-xs text-slate-500">拥有专属店铺链接、自由设定售价，总站统一代充发货</p>
      </div>

      <!-- 注册成功提示 -->
      <div v-if="submitted" class="mt-6 space-y-4 rounded-xl border border-emerald-200 bg-emerald-50 p-5 text-center">
        <CheckCircle2 class="mx-auto h-10 w-10 text-emerald-600" />
        <h2 class="text-base font-bold text-emerald-900">申请已提交，等待总站审核</h2>
        <p class="text-xs leading-relaxed text-emerald-800">
          您的账号 <strong class="font-mono">{{ form.username }}</strong>（分站路径
          <code class="rounded bg-white px-1.5 py-0.5 font-mono">/s/{{ form.slug.toLowerCase() }}</code>）已进入审核队列。审核通过后即可登录代理工作台并向总站预充发货额度。
        </p>
        <div class="flex flex-col gap-2 pt-2 sm:flex-row">
          <router-link
            to="/agent/login"
            class="flex-1 rounded-xl bg-emerald-600 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            前往代理登录
          </router-link>
          <router-link
            to="/"
            class="flex-1 rounded-xl border border-emerald-200 bg-white py-2.5 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
          >
            返回卡网首页
          </router-link>
        </div>
      </div>

      <form v-else class="mt-6 space-y-3.5" @submit.prevent="handleRegister">
        <div class="grid gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">登录账号 *（字母/数字/下划线）</label>
            <input
              v-model="form.username"
              type="text"
              required
              minlength="3"
              placeholder="例如: agent_ming"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">分站专属标识 *（英文/数字/-）</label>
            <input
              v-model="form.slug"
              type="text"
              required
              minlength="2"
              placeholder="例如: ming"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-mono outline-none focus:border-indigo-500"
            />
          </div>
        </div>

        <div class="rounded-lg bg-slate-50 px-3 py-2 text-[11px] text-slate-500">
          您的专属分站地址预览：
          <code class="font-mono font-semibold text-indigo-600">{{ previewUrl }}</code>
        </div>

        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">分站店铺名称 *</label>
          <input
            v-model="form.shop_name"
            type="text"
            required
            placeholder="例如: 小明的 AI 代充铺"
            class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">您的微信号 *（用于审核联系及分站客服展示）</label>
          <input
            v-model="form.contact_wechat"
            type="text"
            required
            placeholder="请填写个人微信号"
            class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        <div class="grid gap-3 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">登录密码 *（至少 6 位）</label>
            <input
              v-model="form.password"
              type="password"
              required
              minlength="6"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">确认密码 *</label>
            <input
              v-model="confirmPassword"
              type="password"
              required
              minlength="6"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none focus:border-indigo-500"
            />
          </div>
        </div>

        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">推广渠道 / 申请备注（选填）</label>
          <textarea
            v-model="form.apply_remark"
            rows="2"
            placeholder="简述您的推广方式或预计日单量，有助于加快审核"
            class="w-full rounded-xl border border-slate-200 p-2.5 text-sm outline-none focus:border-indigo-500"
          />
        </div>

        <p v-if="errorMsg" class="rounded-lg bg-rose-50 px-3 py-2 text-xs font-medium text-rose-600">
          {{ errorMsg }}
        </p>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
        >
          {{ loading ? "提交中..." : "提交代理入驻申请" }}
        </button>
      </form>

      <div class="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-500">
        <router-link to="/" class="hover:text-indigo-600">← 返回卡网首页</router-link>
        <router-link to="/agent/login" class="font-medium text-indigo-600 hover:underline">已有代理账号？去登录</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { CheckCircle2, UserPlus } from "lucide-vue-next";
import { apiClient, extractErrorMessage } from "../../api/client";

const form = reactive({
  username: "",
  password: "",
  slug: "",
  shop_name: "",
  contact_wechat: "",
  apply_remark: "",
});
const confirmPassword = ref("");
const loading = ref(false);
const submitted = ref(false);
const errorMsg = ref("");

const previewUrl = computed(() => {
  const cleanSlug = (form.slug || "your-shop").trim().toLowerCase();
  return `${window.location.origin}/s/${cleanSlug}`;
});

async function handleRegister() {
  errorMsg.value = "";
  if (form.password !== confirmPassword.value) {
    errorMsg.value = "两次输入的密码不一致";
    return;
  }

  loading.value = true;
  try {
    await apiClient.post("/agent/register", {
      username: form.username.trim(),
      password: form.password,
      slug: form.slug.trim().toLowerCase(),
      shop_name: form.shop_name.trim(),
      contact_wechat: form.contact_wechat.trim(),
      apply_remark: form.apply_remark.trim(),
    });
    submitted.value = true;
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, "提交失败，请检查填写内容");
  } finally {
    loading.value = false;
  }
}
</script>
