<template>
  <div class="space-y-4">
    <!-- 代理核心统计看板 -->
    <div v-if="stats" class="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <div class="rounded-2xl border border-emerald-200/80 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">当前可用预充余额</div>
        <div class="mt-1 flex items-baseline gap-1">
          <span class="text-xs font-bold text-emerald-600">¥</span>
          <span class="text-2xl font-extrabold text-emerald-600">{{ stats.balance_yuan.toFixed(2) }}</span>
        </div>
        <div class="mt-1 text-[11px] text-slate-400">下单扣成本，驳回自动退回</div>
      </div>

      <div class="rounded-2xl border border-indigo-200/70 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">累计分站销售额</div>
        <div class="mt-1 flex items-baseline gap-1">
          <span class="text-xs font-bold text-indigo-600">¥</span>
          <span class="text-2xl font-extrabold text-indigo-600">{{ stats.total_sales_yuan.toFixed(2) }}</span>
        </div>
        <div class="mt-1 text-[11px] text-slate-400">有效订单 {{ stats.total_orders - stats.rejected_orders }} 单（处理中 {{ stats.active_orders }}）</div>
      </div>

      <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">累计总站成本</div>
        <div class="mt-1 flex items-baseline gap-1">
          <span class="text-xs font-bold text-slate-500">¥</span>
          <span class="text-2xl font-extrabold text-slate-700">{{ stats.total_cost_yuan.toFixed(2) }}</span>
        </div>
        <div class="mt-1 text-[11px] text-slate-400">已完成 {{ stats.completed_orders }} 单</div>
      </div>

      <div class="rounded-2xl border border-rose-200/70 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">累计分销毛利润</div>
        <div class="mt-1 flex items-baseline gap-1">
          <span class="text-xs font-bold" :class="stats.total_profit_cents >= 0 ? 'text-rose-600' : 'text-amber-600'">¥</span>
          <span
            class="text-2xl font-extrabold"
            :class="stats.total_profit_cents >= 0 ? 'text-rose-600' : 'text-amber-600'"
          >
            {{ stats.total_profit_yuan.toFixed(2) }}
          </span>
        </div>
        <div class="mt-1 text-[11px] text-slate-400">客户实付 - 总站成本</div>
      </div>
    </div>

    <!-- 隐私提示条 -->
    <div class="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-500">
      说明：分站所有订单均自动汇入总站由总站人工充值发货。为保护终端买家账号密码安全，本工作台仅展示订单号、商品、实时状态、售价/成本/利润及总站处理回执。
    </div>

    <!-- 筛选与搜索栏 -->
    <div class="flex flex-col gap-3 rounded-2xl bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="tab in statusTabs"
          :key="tab.value"
          type="button"
          class="rounded-xl px-3 py-1.5 text-xs font-medium transition"
          :class="
            statusFilter === tab.value
              ? 'bg-emerald-600 text-white shadow-sm'
              : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
          "
          @click="changeFilter(tab.value)"
        >
          {{ tab.label }}
        </button>
      </div>

      <div class="flex items-center gap-2">
        <input
          v-model="searchKeyword"
          type="text"
          placeholder="搜索订单号或商品名称..."
          class="w-48 rounded-xl border border-slate-200 px-3 py-1.5 text-xs outline-none focus:border-emerald-500"
          @keyup.enter="loadAll"
        />
        <button
          type="button"
          class="rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
          @click="loadAll"
        >
          刷新
        </button>
      </div>
    </div>

    <div v-if="errorMsg" class="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700">
      {{ errorMsg }}
    </div>

    <div v-if="loading" class="h-44 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

    <div v-else-if="orders.length === 0" class="rounded-2xl bg-white py-14 text-center text-sm text-slate-400 shadow-sm">
      暂无符合条件的分站订单
    </div>

    <!-- 订单列表 -->
    <div v-else class="space-y-3">
      <article
        v-for="ord in orders"
        :key="ord.id"
        class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"
      >
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div class="flex flex-wrap items-center gap-2">
            <span class="font-mono text-sm font-bold text-slate-900">{{ ord.order_no }}</span>
            <span class="rounded-full px-2.5 py-0.5 text-xs font-semibold" :class="statusBadgeClass(ord.status)">
              {{ statusText(ord.status) }}
            </span>
            <span
              class="rounded-md px-2 py-0.5 text-[11px] font-medium"
              :class="ord.payment_method === 'alipay' ? 'bg-blue-50 text-blue-700' : 'bg-emerald-50 text-emerald-700'"
            >
              {{ ord.payment_method === "alipay" ? "支付宝" : "微信支付" }}
            </span>
          </div>
          <span class="text-xs text-slate-500">提交时间：{{ formatLocalTime(ord.created_at) }}</span>
        </div>

        <div class="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <div class="text-xs text-slate-400">商品与数量</div>
            <div class="mt-1 text-sm font-semibold text-slate-900">
              {{ ord.product_name_snapshot }} × {{ ord.quantity }}
            </div>
            <div v-if="ord.queue && !['completed', 'rejected'].includes(ord.status)" class="mt-1 text-xs text-indigo-600">
              {{ ord.queue.queue_message }}
            </div>
          </div>

          <div>
            <div class="text-xs text-slate-400">代理售价（客户实付）</div>
            <div class="mt-1 text-base font-bold text-slate-900">¥{{ ord.total_price_yuan.toFixed(2) }}</div>
          </div>

          <div>
            <div class="text-xs text-slate-400">总站供货成本</div>
            <div class="mt-1 text-base font-bold text-slate-700">¥{{ ord.cost_total_yuan.toFixed(2) }}</div>
          </div>

          <div>
            <div class="text-xs text-slate-400">本单毛利润</div>
            <div
              class="mt-1 text-base font-extrabold"
              :class="ord.status === 'rejected' ? 'text-slate-400 line-through' : ord.profit_cents >= 0 ? 'text-emerald-600' : 'text-amber-600'"
            >
              {{ ord.profit_cents >= 0 ? "+" : "" }}¥{{ ord.profit_yuan.toFixed(2) }}
            </div>
            <div v-if="ord.status === 'rejected'" class="text-[11px] text-rose-600">已驳回，成本已退回余额</div>
          </div>
        </div>

        <div v-if="ord.admin_remark" class="mt-3 rounded-xl bg-indigo-50 px-3.5 py-2.5 text-xs text-indigo-900">
          <strong>总站处理回执：</strong>{{ ord.admin_remark }}
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from "vue";
import { apiClient, extractErrorMessage } from "../../api/client";
import { formatLocalTime } from "../../utils/orderStorage";

const statusTabs = [
  { label: "全部订单", value: "all" },
  { label: "处理队列中", value: "active" },
  { label: "待核验", value: "pending_verify" },
  { label: "排队中", value: "queued" },
  { label: "充值中", value: "processing" },
  { label: "已完成", value: "completed" },
  { label: "已驳回", value: "rejected" },
];

const statusFilter = ref("all");
const searchKeyword = ref("");
const orders = ref([]);
const stats = ref(null);
const loading = ref(true);
const errorMsg = ref("");
let timerId = null;

function statusText(status) {
  const map = {
    pending_verify: "待核验",
    queued: "排队中",
    processing: "充值中",
    completed: "已完成",
    rejected: "已驳回",
  };
  return map[status] || status;
}

function statusBadgeClass(status) {
  const map = {
    pending_verify: "bg-amber-50 text-amber-700",
    queued: "bg-sky-50 text-sky-700",
    processing: "bg-indigo-50 text-indigo-700",
    completed: "bg-emerald-50 text-emerald-700",
    rejected: "bg-rose-50 text-rose-700",
  };
  return map[status] || "bg-slate-100 text-slate-600";
}

async function loadAll(silent = false) {
  if (!silent) loading.value = true;
  errorMsg.value = "";
  try {
    const [statsRes, ordersRes] = await Promise.all([
      apiClient.get("/agent/stats"),
      apiClient.get("/agent/orders", {
        params: { status_filter: statusFilter.value, q: searchKeyword.value.trim() },
      }),
    ]);
    stats.value = statsRes.data;
    orders.value = ordersRes.data;
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, "加载代理订单数据失败");
  } finally {
    loading.value = false;
  }
}

function changeFilter(val) {
  statusFilter.value = val;
  loadAll();
}

onMounted(() => {
  loadAll();
  timerId = setInterval(() => loadAll(true), 20000);
});

onUnmounted(() => {
  if (timerId) clearInterval(timerId);
});
</script>
