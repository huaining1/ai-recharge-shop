<template>
  <div class="min-h-screen bg-slate-50 pb-16">
    <header class="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div class="mx-auto flex max-w-4xl items-center justify-between px-4 py-3">
        <router-link :to="homePath" class="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900">
          <ArrowLeft class="h-4 w-4" />
          <span>继续选购</span>
        </router-link>
        <span class="text-sm font-semibold text-slate-900">排队进度与订单查询</span>
        <button
          type="button"
          class="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 hover:text-emerald-700"
          @click="csModalOpen = true"
        >
          <MessageCircle class="h-4 w-4" />
          <span>联系客服</span>
        </button>
      </div>
    </header>

    <main class="mx-auto max-w-4xl space-y-5 px-4 pt-5">
      <!-- Lookup Form -->
      <section class="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
        <form class="flex flex-col gap-2.5 sm:flex-row" @submit.prevent="manualLookup">
          <input
            v-model="lookupOrderNo"
            type="text"
            placeholder="输入订单号（如 ORD...）"
            class="flex-1 rounded-xl border border-slate-200 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <input
            v-model="lookupCredential"
            type="text"
            placeholder="查询码（或填写付款时的转账单号）"
            class="flex-1 rounded-xl border border-slate-200 px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            class="inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Search class="h-4 w-4" />
            查询排队
          </button>
        </form>

        <div v-if="recentOrders.length > 0" class="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-2.5 text-xs">
          <span class="text-slate-400">本机历史订单：</span>
          <button
            v-for="item in recentOrders"
            :key="item.order_no"
            type="button"
            class="rounded-lg px-2.5 py-1 transition"
            :class="
              item.order_no === order?.order_no
                ? 'bg-indigo-600 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            "
            @click="selectSavedOrder(item)"
          >
            {{ item.product_name }} (#{{ item.order_no.slice(-6) }})
          </button>
        </div>
      </section>

      <div
        v-if="errorMsg"
        class="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700"
      >
        {{ errorMsg }}
      </div>

      <div v-if="loading" class="h-64 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

      <template v-else-if="order">
        <!-- Hero Queue Status Card -->
        <section
          class="rounded-2xl p-6 text-white shadow-lg"
          :class="heroGradientClass"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-xs font-semibold">
              <Sparkles class="h-3.5 w-3.5" />
              {{ statusLabel(order.status) }}
            </span>

            <button
              type="button"
              class="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-xs font-medium hover:bg-white/30"
              @click="fetchOrder()"
            >
              <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': refreshing }" />
              <span>刷新进度 ({{ countdown }}s)</span>
            </button>
          </div>

          <!-- Active Waiting Display -->
          <div v-if="order.status === 'pending_verify' || order.status === 'queued'" class="mt-5 grid gap-4 sm:grid-cols-2">
            <div class="rounded-xl bg-white/15 p-4 backdrop-blur-sm">
              <div class="text-xs text-white/80">前面未处理排队数</div>
              <div class="mt-1 flex items-baseline gap-2">
                <span class="text-4xl font-extrabold">{{ order.queue.ahead_count }}</span>
                <span class="text-sm text-white/90">单在您前面</span>
              </div>
            </div>

            <div class="rounded-xl bg-white/15 p-4 backdrop-blur-sm">
              <div class="text-xs text-white/80">预计处理时间</div>
              <div v-if="order.queue.is_open" class="mt-1">
                <div class="text-2xl font-extrabold">
                  约 {{ order.queue.eta_min_minutes }} ~ {{ order.queue.eta_max_minutes }} 分钟
                </div>
                <div v-if="order.queue.estimated_finish_at" class="mt-1 text-xs text-white/80">
                  预计 {{ formatLocalTime(order.queue.estimated_finish_at) }} 前完成
                </div>
              </div>
              <div v-else class="mt-1 text-sm font-semibold">
                店主当前休息中（{{ order.queue.business_hours_text }}）
              </div>
            </div>
          </div>

          <p class="mt-4 text-sm font-medium text-white/95">
            {{ order.queue.queue_message }}
          </p>

          <!-- 4-step progress stepper -->
          <div v-if="order.status !== 'rejected'" class="mt-6 grid grid-cols-4 gap-2 text-center text-[11px]">
            <div v-for="(step, idx) in steps" :key="step.key" class="flex flex-col items-center">
              <div
                class="flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold"
                :class="stepReached(idx) ? 'bg-white text-indigo-700' : 'bg-white/20 text-white/70'"
              >
                {{ idx + 1 }}
              </div>
              <span class="mt-1.5" :class="stepReached(idx) ? 'font-semibold text-white' : 'text-white/70'">
                {{ step.label }}
              </span>
            </div>
          </div>

          <!-- Admin Remark (completed receipt or rejection reason) -->
          <div
            v-if="order.admin_remark"
            class="mt-4 rounded-xl bg-white/20 px-4 py-3 text-sm text-white"
          >
            <strong>店主处理备注：</strong>{{ order.admin_remark }}
          </div>
        </section>

        <div class="grid gap-5 md:grid-cols-5">
          <!-- Order Details -->
          <section class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm md:col-span-3">
            <div class="flex items-center justify-between border-b border-slate-100 pb-3">
              <h2 class="text-base font-bold text-slate-900">订单信息</h2>
              <div class="flex items-center gap-2">
                <button
                  type="button"
                  class="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                  @click="copyTrackLink"
                >
                  <Link2 class="h-3.5 w-3.5" />
                  {{ copiedLink ? "已复制查单链接" : "复制查单链接" }}
                </button>
                <button
                  type="button"
                  class="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-200"
                  @click="copyOrderNo"
                >
                  <Copy class="h-3.5 w-3.5" />
                  {{ copiedOrder ? "已复制单号" : "复制单号" }}
                </button>
              </div>
            </div>

            <dl class="mt-4 space-y-2.5 text-sm">
              <div class="flex justify-between gap-4">
                <dt class="text-slate-500">订单号</dt>
                <dd class="font-mono font-medium text-slate-900">{{ order.order_no }}</dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="text-slate-500">购买商品</dt>
                <dd class="text-right font-medium text-slate-900">{{ order.product_name }} x {{ order.quantity }}</dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="text-slate-500">实付金额</dt>
                <dd class="font-bold text-rose-600">
                  ¥{{ order.total_price_yuan.toFixed(2) }}（{{ order.payment_method === "alipay" ? "支付宝" : "微信" }}）
                </dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="text-slate-500">转账单号</dt>
                <dd class="font-mono text-slate-700">{{ order.trade_no_masked }}</dd>
              </div>
              <div class="flex justify-between gap-4">
                <dt class="text-slate-500">提交时间</dt>
                <dd class="text-slate-700">{{ formatLocalTime(order.created_at) }}</dd>
              </div>
              <div v-if="order.started_at" class="flex justify-between gap-4">
                <dt class="text-slate-500">开始处理</dt>
                <dd class="text-slate-700">{{ formatLocalTime(order.started_at) }}</dd>
              </div>
              <div v-if="order.completed_at" class="flex justify-between gap-4">
                <dt class="text-slate-500">完成时间</dt>
                <dd class="font-medium text-emerald-700">{{ formatLocalTime(order.completed_at) }}</dd>
              </div>

              <div v-for="entry in order.form_entries" :key="entry.key" class="flex justify-between gap-4">
                <dt class="text-slate-500">{{ entry.label }}</dt>
                <dd class="text-right text-slate-800">{{ entry.value }}</dd>
              </div>

              <div v-if="order.contact_info_masked" class="flex justify-between gap-4">
                <dt class="text-slate-500">预留联系</dt>
                <dd class="text-right text-slate-700">{{ order.contact_info_masked }}</dd>
              </div>
              <div v-if="order.customer_remark" class="flex justify-between gap-4">
                <dt class="text-slate-500">订单留言</dt>
                <dd class="text-right text-slate-700">{{ order.customer_remark }}</dd>
              </div>
            </dl>
          </section>

          <!-- Customer Service WeChat Card -->
          <section class="flex flex-col items-center justify-between rounded-2xl border border-emerald-200 bg-white p-5 text-center shadow-sm md:col-span-2">
            <div>
              <div class="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                <MessageCircle class="h-3.5 w-3.5" />
                添加客服微信
              </div>
              <p class="mt-2 text-xs text-slate-500">
                如需催单、补充验证码或咨询充值进度，请扫码添加客服微信并发送您的订单号
              </p>
            </div>

            <div
              v-if="order.cs_wechat_qr_url"
              class="my-3 overflow-hidden rounded-xl border border-slate-200 bg-white p-2 shadow-sm"
            >
              <img :src="order.cs_wechat_qr_url" alt="客服微信二维码" class="h-40 w-40 object-contain" />
            </div>
            <div
              v-else
              class="my-3 flex h-36 w-36 flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-3 text-[11px] text-slate-400"
            >
              <QrCode class="mb-1.5 h-7 w-7" />
              店主暂未上传客服二维码
            </div>

            <div class="w-full space-y-2">
              <div v-if="order.cs_wechat_id" class="text-xs text-slate-600">
                微信号：<strong class="text-slate-900">{{ order.cs_wechat_id }}</strong>
              </div>
              <button
                type="button"
                class="w-full rounded-xl bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                @click="copyOrderNo"
              >
                {{ copiedOrder ? "订单号已复制，快发给客服吧" : "复制订单号发送给客服" }}
              </button>
            </div>
          </section>
        </div>
      </template>

      <section v-else-if="!errorMsg" class="rounded-2xl bg-white p-10 text-center text-sm text-slate-500 shadow-sm">
        请输入订单号与查询凭证，或从上方点击您的历史订单查看实时排队进度。
      </section>
    </main>

    <CustomerServiceModal
      :open="csModalOpen"
      :qr-url="order?.cs_wechat_qr_url || ''"
      :wechat-id="order?.cs_wechat_id || ''"
      :order-no="order?.order_no || ''"
      @close="csModalOpen = false"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ArrowLeft,
  Copy,
  Link2,
  MessageCircle,
  QrCode,
  RefreshCw,
  Search,
  Sparkles,
} from "lucide-vue-next";
import { apiClient, extractErrorMessage } from "../api/client";
import CustomerServiceModal from "../components/CustomerServiceModal.vue";
import { copyText, formatLocalTime, getRecentOrders } from "../utils/orderStorage";

const route = useRoute();
const router = useRouter();

// 兼容总站 /track 与代理分站 /s/:slug/track
const agentSlug = computed(() => String(route.params.slug || "").trim().toLowerCase());
const homePath = computed(() => (agentSlug.value ? `/s/${agentSlug.value}` : "/"));
const trackPath = computed(() => (agentSlug.value ? `/s/${agentSlug.value}/track` : "/track"));

const loading = ref(false);
const refreshing = ref(false);
const errorMsg = ref("");
const order = ref(null);
const recentOrders = ref([]);
const csModalOpen = ref(false);
const copiedOrder = ref(false);
const copiedLink = ref(false);
const defaultDocTitle = document.title;

const lookupOrderNo = ref("");
const lookupCredential = ref("");
const countdown = ref(15);
let timerId = null;

const steps = [
  { key: "pending_verify", label: "待核验" },
  { key: "queued", label: "排队中" },
  { key: "processing", label: "充值中" },
  { key: "completed", label: "已完成" },
];

const heroGradientClass = computed(() => {
  if (!order.value) return "bg-indigo-600";
  switch (order.value.status) {
    case "completed":
      return "bg-gradient-to-br from-emerald-600 to-teal-600";
    case "rejected":
      return "bg-gradient-to-br from-rose-600 to-red-600";
    case "processing":
      return "bg-gradient-to-br from-blue-600 to-indigo-600";
    default:
      return "bg-gradient-to-br from-indigo-600 to-violet-600";
  }
});

function statusLabel(status) {
  const map = {
    pending_verify: "已提交 · 等待核验付款",
    queued: "核验通过 · 排队等待处理",
    processing: "正在为您加紧充值",
    completed: "充值已完成",
    rejected: "订单异常 / 已驳回",
  };
  return map[status] || status;
}

function stepReached(idx) {
  const currentIdx = steps.findIndex((s) => s.key === order.value?.status);
  return currentIdx >= idx;
}

async function fetchOrder(silent = false) {
  const orderNo = String(route.query.order_no || lookupOrderNo.value || "").trim();
  const token = String(route.query.token || "").trim();
  const tradeNo = String(route.query.trade_no || "").trim();
  const credential = String(route.query.credential || "").trim();
  if (!orderNo) return;

  if (!silent) loading.value = !order.value;
  refreshing.value = true;
  errorMsg.value = "";
  try {
    const params = { order_no: orderNo };
    if (token) params.token = token;
    else if (tradeNo) params.trade_no = tradeNo;
    else if (credential) params.credential = credential;

    const { data } = await apiClient.get("/orders/track", { params });
    order.value = data;
    countdown.value = 15;
    document.title = `【${statusLabel(data.status)}】${data.order_no}`;
  } catch (err) {
    order.value = null;
    document.title = defaultDocTitle;
    errorMsg.value = extractErrorMessage(err, "查询失败，请核对订单号与查询凭证");
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}

function manualLookup() {
  const ordNo = lookupOrderNo.value.trim();
  const cred = lookupCredential.value.trim();
  if (!ordNo || !cred) {
    errorMsg.value = "请填写订单号及查询码（或转账单号）";
    return;
  }
  router.replace({
    path: trackPath.value,
    query: { order_no: ordNo, credential: cred },
  });
}

function selectSavedOrder(item) {
  router.replace({
    path: trackPath.value,
    query: { order_no: item.order_no, token: item.query_token },
  });
}

async function copyOrderNo() {
  if (!order.value) return;
  const ok = await copyText(order.value.order_no);
  if (ok) {
    copiedOrder.value = true;
    setTimeout(() => {
      copiedOrder.value = false;
    }, 2000);
  }
}

async function copyTrackLink() {
  if (!order.value) return;
  const ok = await copyText(window.location.href);
  if (ok) {
    copiedLink.value = true;
    setTimeout(() => {
      copiedLink.value = false;
    }, 2000);
  }
}

watch(
  () => route.query,
  (q) => {
    if (q.order_no) {
      lookupOrderNo.value = String(q.order_no);
      lookupCredential.value = String(q.token || q.trade_no || q.credential || "");
      fetchOrder();
    } else {
      order.value = null;
      document.title = defaultDocTitle;
    }
  },
  { immediate: true }
);

onMounted(() => {
  recentOrders.value = getRecentOrders();
  if (!route.query.order_no && recentOrders.value.length > 0) {
    const latest = recentOrders.value[0];
    router.replace({
      path: trackPath.value,
      query: { order_no: latest.order_no, token: latest.query_token },
    });
  }

  timerId = setInterval(() => {
    if (!order.value || ["completed", "rejected"].includes(order.value.status)) return;
    countdown.value -= 1;
    if (countdown.value <= 0) {
      fetchOrder(true);
    }
  }, 1000);
});

onUnmounted(() => {
  if (timerId) clearInterval(timerId);
  document.title = defaultDocTitle;
});
</script>
