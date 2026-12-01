<template>
  <div v-if="loading" class="h-64 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

  <div v-else class="space-y-6">
    <div
      v-if="toast.text"
      class="fixed bottom-5 right-5 z-50 rounded-xl px-4 py-2.5 text-xs font-medium text-white shadow-lg"
      :class="toast.isError ? 'bg-rose-600' : 'bg-slate-900'"
    >
      {{ toast.text }}
    </div>

    <!-- 余额与专属分站链接 -->
    <section class="rounded-2xl bg-gradient-to-br from-emerald-600 to-teal-600 p-5 text-white shadow-md">
      <div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div class="text-xs text-emerald-100">当前可用于自动扣成本的预充余额</div>
          <div class="mt-1 flex items-baseline gap-1">
            <span class="text-sm font-bold">¥</span>
            <span class="text-3xl font-extrabold">{{ profile.balance_yuan.toFixed(2) }}</span>
          </div>
          <p class="mt-1 text-xs text-emerald-100">
            余额不足时客户将无法下单，请联系总站管理员转账充值加款。
          </p>
        </div>

        <div class="rounded-xl bg-white/15 p-3.5 backdrop-blur-sm">
          <div class="text-xs text-emerald-100">我的专属分站卖货链接</div>
          <div class="mt-1 flex items-center gap-2">
            <code class="rounded bg-black/20 px-2 py-1 text-xs font-mono">{{ shopUrl }}</code>
            <button
              type="button"
              class="rounded-lg bg-white px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
              @click="copyUrl"
            >
              复制
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- 代理自有收款码与客服二维码 -->
    <section class="rounded-2xl bg-white p-5 shadow-sm">
      <h2 class="text-base font-bold text-slate-900">分站收款码与客服微信设置</h2>
      <p class="mt-1 text-xs text-slate-500">
        客户通过您的专属分站下单时，将直接扫这里上传的<strong>您的支付宝 / 微信收款码</strong>向您付款，并看到您的客服微信。
      </p>

      <div class="mt-4 grid gap-4 sm:grid-cols-3">
        <div
          v-for="item in qrCards"
          :key="item.type"
          class="flex flex-col items-center rounded-2xl border border-slate-200 p-4 text-center"
        >
          <span class="text-sm font-semibold text-slate-800">{{ item.label }}</span>
          <div class="my-3 flex h-40 w-40 items-center justify-center overflow-hidden rounded-xl border border-slate-100 bg-slate-50">
            <img v-if="profile[item.urlKey]" :src="profile[item.urlKey]" :alt="item.label" class="h-full w-full object-contain" />
            <span v-else class="px-3 text-xs text-slate-400">尚未上传</span>
          </div>
          <div class="flex items-center gap-2">
            <label class="cursor-pointer rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700">
              <span>{{ profile[item.urlKey] ? "更换图片" : "上传二维码" }}</span>
              <input type="file" accept="image/*" class="hidden" @change="(e) => uploadQr(item.type, e)" />
            </label>
            <button
              v-if="profile[item.urlKey]"
              type="button"
              class="rounded-lg bg-rose-50 px-2.5 py-1.5 text-xs text-rose-600 hover:bg-rose-100"
              @click="deleteQr(item.type)"
            >
              移除
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- 分站基础资料 -->
    <form class="rounded-2xl bg-white p-5 shadow-sm" @submit.prevent="saveProfile">
      <h2 class="text-base font-bold text-slate-900">分站展示资料</h2>
      <div class="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">分站店铺名称</label>
          <input v-model="profile.shop_name" type="text" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">客服微信号</label>
          <input v-model="profile.contact_wechat" type="text" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
        </div>
      </div>
      <div class="mt-4">
        <label class="mb-1 block text-xs font-medium text-slate-600">分站首页公告</label>
        <textarea v-model="profile.announcement" rows="2" class="w-full rounded-xl border border-slate-200 p-3 text-sm" />
      </div>
      <div class="mt-4 flex justify-end">
        <button
          type="submit"
          :disabled="savingProfile"
          class="rounded-xl bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
        >
          {{ savingProfile ? "保存中..." : "保存分站资料" }}
        </button>
      </div>
    </form>

    <!-- 资金流水明细 -->
    <section class="rounded-2xl bg-white p-5 shadow-sm">
      <div class="flex items-center justify-between">
        <h2 class="text-base font-bold text-slate-900">预充成本余额变动流水</h2>
        <button type="button" class="text-xs font-medium text-emerald-600 hover:underline" @click="loadData">刷新</button>
      </div>
      <div v-if="logs.length === 0" class="py-8 text-center text-xs text-slate-400">暂无余额变动记录</div>
      <div v-else class="mt-3 overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead>
            <tr class="border-b border-slate-100 text-slate-400">
              <th class="py-2 pr-3 font-medium">时间</th>
              <th class="py-2 pr-3 font-medium">类型</th>
              <th class="py-2 pr-3 font-medium">变动金额</th>
              <th class="py-2 pr-3 font-medium">变动后余额</th>
              <th class="py-2 font-medium">说明 / 关联单号</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="log in logs" :key="log.id">
              <td class="py-2.5 pr-3 text-slate-500">{{ formatLocalTime(log.created_at) }}</td>
              <td class="py-2.5 pr-3 font-medium text-slate-700">{{ actionLabel(log.action_type) }}</td>
              <td
                class="py-2.5 pr-3 font-bold"
                :class="log.change_cents >= 0 ? 'text-emerald-600' : 'text-rose-600'"
              >
                {{ log.change_cents >= 0 ? "+" : "" }}¥{{ log.change_yuan.toFixed(2) }}
              </td>
              <td class="py-2.5 pr-3 font-medium text-slate-700">¥{{ log.balance_after_yuan.toFixed(2) }}</td>
              <td class="py-2.5 text-slate-500">{{ log.remark }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 修改登录密码 -->
    <form class="rounded-2xl bg-white p-5 shadow-sm" @submit.prevent="changePassword">
      <h2 class="text-base font-bold text-slate-900">修改登录密码</h2>
      <div class="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">原密码</label>
          <input v-model="pwdForm.old_password" type="password" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
        </div>
        <div>
          <label class="mb-1 block text-xs font-medium text-slate-600">新密码（至少 6 位）</label>
          <input v-model="pwdForm.new_password" type="password" required minlength="6" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
        </div>
      </div>
      <div class="mt-4 flex justify-end">
        <button
          type="submit"
          class="rounded-xl bg-slate-800 px-5 py-2 text-xs font-semibold text-white hover:bg-slate-900"
        >
          修改密码
        </button>
      </div>
    </form>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { apiClient, extractErrorMessage } from "../../api/client";
import { copyText, formatLocalTime } from "../../utils/orderStorage";

const qrCards = [
  { type: "alipay", label: "我的支付宝收款码", urlKey: "alipay_qr_url" },
  { type: "wechat_pay", label: "我的微信收款码", urlKey: "wechat_pay_qr_url" },
  { type: "cs_wechat", label: "我的客服微信二维码", urlKey: "cs_wechat_qr_url" },
];

const loading = ref(true);
const savingProfile = ref(false);
const profile = ref({
  slug: "",
  shop_name: "",
  announcement: "",
  contact_wechat: "",
  balance_yuan: 0,
  alipay_qr_url: null,
  wechat_pay_qr_url: null,
  cs_wechat_qr_url: null,
});
const logs = ref([]);
const toast = ref({ text: "", isError: false });
const pwdForm = reactive({ old_password: "", new_password: "" });

const shopUrl = computed(() => `${window.location.origin}/s/${profile.value.slug}`);

function showToast(text, isError = false) {
  toast.value = { text, isError };
  setTimeout(() => {
    toast.value = { text: "", isError: false };
  }, 2400);
}

function actionLabel(t) {
  const map = {
    topup: "总站加款",
    adjust: "余额调整",
    order_deduct: "下单扣成本",
    order_refund: "驳回退回成本",
  };
  return map[t] || t;
}

async function copyUrl() {
  const ok = await copyText(shopUrl.value);
  showToast(ok ? "分站推广链接已复制" : "复制失败", !ok);
}

async function loadData() {
  loading.value = true;
  try {
    const [profRes, logRes] = await Promise.all([
      apiClient.get("/agent/profile"),
      apiClient.get("/agent/balance-logs"),
    ]);
    profile.value = profRes.data;
    logs.value = logRes.data;
  } catch (err) {
    showToast(extractErrorMessage(err, "加载代理设置失败"), true);
  } finally {
    loading.value = false;
  }
}

async function uploadQr(qrType, event) {
  const file = event.target.files?.[0];
  if (!file) return;
  const formData = new FormData();
  formData.append("qr_type", qrType);
  formData.append("file", file);
  try {
    const { data } = await apiClient.post("/agent/qrcode", formData);
    profile.value = data;
    showToast("二维码已更新");
  } catch (err) {
    showToast(extractErrorMessage(err, "上传二维码失败"), true);
  } finally {
    event.target.value = "";
  }
}

async function deleteQr(qrType) {
  try {
    const { data } = await apiClient.delete(`/agent/qrcode/${qrType}`);
    profile.value = data;
    showToast("二维码已移除");
  } catch (err) {
    showToast(extractErrorMessage(err, "移除失败"), true);
  }
}

async function saveProfile() {
  savingProfile.value = true;
  try {
    const { data } = await apiClient.put("/agent/profile", {
      shop_name: profile.value.shop_name,
      announcement: profile.value.announcement,
      contact_wechat: profile.value.contact_wechat,
    });
    profile.value = data;
    showToast("分站资料已保存");
  } catch (err) {
    showToast(extractErrorMessage(err, "保存失败"), true);
  } finally {
    savingProfile.value = false;
  }
}

async function changePassword() {
  try {
    await apiClient.put("/agent/password", { ...pwdForm });
    pwdForm.old_password = "";
    pwdForm.new_password = "";
    showToast("密码已修改");
  } catch (err) {
    showToast(extractErrorMessage(err, "修改密码失败"), true);
  }
}

onMounted(loadData);
</script>
