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

    <!-- QR Codes Upload Section -->
    <section class="rounded-2xl bg-white p-5 shadow-sm">
      <h2 class="text-base font-bold text-slate-900">收款码与客服微信二维码设置</h2>
      <p class="mt-1 text-xs text-slate-500">上传后客户前台付款与排队页面将立即生效，支持随时更换</p>

      <div class="mt-4 grid gap-4 sm:grid-cols-3">
        <div
          v-for="item in qrCards"
          :key="item.type"
          class="flex flex-col items-center rounded-2xl border border-slate-200 p-4 text-center"
        >
          <span class="text-sm font-semibold text-slate-800">{{ item.label }}</span>
          <div class="my-3 flex h-40 w-40 items-center justify-center overflow-hidden rounded-xl border border-slate-100 bg-slate-50">
            <img v-if="settings[item.urlKey]" :src="settings[item.urlKey]" :alt="item.label" class="h-full w-full object-contain" />
            <span v-else class="px-3 text-xs text-slate-400">尚未上传</span>
          </div>
          <div class="flex items-center gap-2">
            <label class="cursor-pointer rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700">
              <span>{{ settings[item.urlKey] ? "更换图片" : "上传二维码" }}</span>
              <input type="file" accept="image/*" class="hidden" @change="(e) => uploadQr(item.type, e)" />
            </label>
            <button
              v-if="settings[item.urlKey]"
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

    <!-- Store & Queue & Push Form -->
    <form class="space-y-6" @submit.prevent="saveSettings">
      <section class="rounded-2xl bg-white p-5 shadow-sm">
        <div class="flex items-center justify-between">
          <h2 class="text-base font-bold text-slate-900">店铺状态与排队时间参数</h2>
          <label class="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-semibold">
            <input v-model="settings.is_open" type="checkbox" class="rounded text-emerald-600" />
            <span :class="settings.is_open ? 'text-emerald-700' : 'text-amber-700'">
              {{ settings.is_open ? "营业接单中" : "休息中（前台提示非营业时间）" }}
            </span>
          </label>
        </div>

        <div class="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">店铺名称</label>
            <input v-model="settings.shop_name" type="text" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">营业时间展示文案</label>
            <input v-model="settings.business_hours_text" type="text" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">客服微信号（供客户一键复制）</label>
            <input v-model="settings.cs_wechat_id" type="text" placeholder="例如: my_ai_kf" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">默认每单预估耗时（分钟）</label>
            <input v-model.number="settings.default_minutes_per_order" type="number" min="1" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">全局额外缓冲时间（分钟）</label>
            <input v-model.number="settings.buffer_minutes" type="number" min="0" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">完成后自动脱敏清理小时数（0 为关闭）</label>
            <input v-model.number="settings.auto_desensitize_hours" type="number" min="0" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
        </div>

        <div class="mt-4">
          <label class="mb-1 block text-xs font-medium text-slate-600">首页店铺公告</label>
          <textarea v-model="settings.announcement" rows="2" class="w-full rounded-xl border border-slate-200 p-3 text-sm" />
        </div>
      </section>

      <!-- WeChat Push Notification Section -->
      <section class="rounded-2xl bg-white p-5 shadow-sm">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 class="text-base font-bold text-slate-900">新订单微信推送配置</h2>
            <p class="text-xs text-slate-500">支持 WxPusher（推荐）/ 企业微信机器人 / Server酱，本地开发测试即可直接推到手机微信</p>
          </div>

          <button
            type="button"
            :disabled="testingPush"
            class="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
            @click="sendTestPush"
          >
            {{ testingPush ? "正在发送测试..." : "发送测试微信推送" }}
          </button>
        </div>

        <div class="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">推送通道</label>
            <select v-model="settings.push_provider" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm">
              <option value="none">暂不开启 (none)</option>
              <option value="wxpusher">WxPusher（免费不限条数 · 个人微信服务号）</option>
              <option value="wecom">企业微信群机器人 Webhook（永久免费）</option>
              <option value="serverchan">Server酱 Turbo（每日免费限条数）</option>
            </select>
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">推送消息中的后台直达链接</label>
            <input v-model="settings.push_config.admin_base_url" type="text" placeholder="http://localhost:5173/admin" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
        </div>

        <div v-if="settings.push_provider === 'wxpusher'" class="mt-4 grid gap-4 rounded-xl bg-indigo-50/50 p-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-700">WxPusher AppToken</label>
            <input v-model="settings.push_config.wxpusher_app_token" type="text" placeholder="AT_xxxxxxxx..." class="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm" />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-700">接收人 UID（多个可用英文逗号分隔）</label>
            <input v-model="settings.push_config.wxpusher_uid" type="text" placeholder="UID_xxxxxxxx..." class="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm" />
          </div>
          <p class="text-[11px] text-slate-500 sm:col-span-2">
            配置方法：在 wxpusher.zjiecode.com 创建应用获得 AppToken，用个人微信扫码关注自己创建的应用即可在控制台看到 UID。
          </p>
        </div>

        <div v-if="settings.push_provider === 'wecom'" class="mt-4 rounded-xl bg-emerald-50/50 p-4">
          <label class="mb-1 block text-xs font-medium text-slate-700">企业微信群机器人 Webhook URL</label>
          <input
            v-model="settings.push_config.wecom_webhook_url"
            type="text"
            placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=..."
            class="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
          />
          <p class="mt-1.5 text-[11px] text-slate-500">
            在企业微信群聊中右上角「添加群机器人」复制 Webhook 地址即可；若个人微信已启用企业微信插件，可直接在微信内接收提醒。
          </p>
        </div>

        <div v-if="settings.push_provider === 'serverchan'" class="mt-4 rounded-xl bg-amber-50/50 p-4">
          <label class="mb-1 block text-xs font-medium text-slate-700">Server酱 SendKey</label>
          <input
            v-model="settings.push_config.serverchan_sendkey"
            type="text"
            placeholder="SCT..."
            class="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm"
          />
        </div>

        <div
          v-if="pushFeedback"
          class="mt-4 rounded-xl px-4 py-2.5 text-xs font-medium"
          :class="pushFeedback.success ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'"
        >
          {{ pushFeedback.message }}
        </div>
      </section>

      <div class="flex items-center justify-between">
        <span v-if="saveNotice" class="text-xs font-medium text-emerald-600">{{ saveNotice }}</span>
        <span v-else />
        <button
          type="submit"
          :disabled="saving"
          class="rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
        >
          {{ saving ? "保存中..." : "保存全部设置" }}
        </button>
      </div>
    </form>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { apiClient, extractErrorMessage } from "../../api/client";

const qrCards = [
  { type: "alipay", label: "支付宝收款码", urlKey: "alipay_qr_url" },
  { type: "wechat_pay", label: "微信收款码", urlKey: "wechat_pay_qr_url" },
  { type: "cs_wechat", label: "客服微信二维码", urlKey: "cs_wechat_qr_url" },
];

const loading = ref(true);
const saving = ref(false);
const testingPush = ref(false);
const saveNotice = ref("");
const pushFeedback = ref(null);
const toast = ref({ text: "", isError: false });

function showToast(text, isError = false) {
  toast.value = { text, isError };
  setTimeout(() => {
    toast.value = { text: "", isError: false };
  }, 2600);
}

const settings = ref({
  shop_name: "",
  announcement: "",
  is_open: true,
  business_hours_text: "",
  default_minutes_per_order: 5,
  buffer_minutes: 2,
  alipay_qr_url: null,
  wechat_pay_qr_url: null,
  cs_wechat_qr_url: null,
  cs_wechat_id: "",
  auto_desensitize_hours: 24,
  push_provider: "none",
  push_config: {
    wxpusher_app_token: "",
    wxpusher_uid: "",
    serverchan_sendkey: "",
    wecom_webhook_url: "",
    admin_base_url: "",
  },
});

async function loadSettings() {
  loading.value = true;
  try {
    const { data } = await apiClient.get("/admin/settings");
    settings.value = data;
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
    const { data } = await apiClient.post("/admin/settings/qrcode", formData);
    settings.value = data;
    showToast("二维码已更新");
  } catch (err) {
    showToast(extractErrorMessage(err, "上传二维码失败"), true);
  } finally {
    event.target.value = "";
  }
}

async function deleteQr(qrType) {
  try {
    const { data } = await apiClient.delete(`/admin/settings/qrcode/${qrType}`);
    settings.value = data;
    showToast("二维码已移除");
  } catch (err) {
    showToast(extractErrorMessage(err, "移除二维码失败"), true);
  }
}

async function saveSettings() {
  saving.value = true;
  saveNotice.value = "";
  try {
    const { data } = await apiClient.put("/admin/settings", {
      shop_name: settings.value.shop_name,
      announcement: settings.value.announcement,
      is_open: settings.value.is_open,
      business_hours_text: settings.value.business_hours_text,
      default_minutes_per_order: settings.value.default_minutes_per_order,
      buffer_minutes: settings.value.buffer_minutes,
      cs_wechat_id: settings.value.cs_wechat_id,
      auto_desensitize_hours: settings.value.auto_desensitize_hours,
      push_provider: settings.value.push_provider,
      push_config: settings.value.push_config,
    });
    settings.value = data;
    saveNotice.value = "设置已保存并立即生效";
    showToast("设置已保存并立即生效");
    setTimeout(() => { saveNotice.value = ""; }, 2500);
  } catch (err) {
    showToast(extractErrorMessage(err, "保存失败"), true);
  } finally {
    saving.value = false;
  }
}

async function sendTestPush() {
  testingPush.value = true;
  pushFeedback.value = null;
  try {
    const { data } = await apiClient.post("/admin/settings/test-push", {
      push_provider: settings.value.push_provider,
      push_config: settings.value.push_config,
    });
    pushFeedback.value = data;
  } catch (err) {
    pushFeedback.value = {
      success: false,
      message: extractErrorMessage(err, "测试请求失败"),
    };
  } finally {
    testingPush.value = false;
  }
}

onMounted(loadSettings);
</script>
