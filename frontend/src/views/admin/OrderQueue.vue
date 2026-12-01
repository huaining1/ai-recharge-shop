<template>
  <div class="space-y-4">
    <!-- Overview Stats Cards -->
    <div v-if="stats" class="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <div class="rounded-2xl border border-amber-200/70 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">待核验付款</div>
        <div class="mt-1 flex items-baseline gap-2">
          <span class="text-2xl font-extrabold text-amber-600">{{ stats.pending_verify }}</span>
          <span class="text-[11px] text-slate-400">单需核对截图</span>
        </div>
      </div>
      <div class="rounded-2xl border border-indigo-200/70 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">排队 & 处理中</div>
        <div class="mt-1 flex items-baseline gap-2">
          <span class="text-2xl font-extrabold text-indigo-600">{{ stats.queued + stats.processing }}</span>
          <span class="text-[11px] text-slate-400">排队 {{ stats.queued }} / 处理 {{ stats.processing }}</span>
        </div>
      </div>
      <div class="rounded-2xl border border-emerald-200/70 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">今日订单 / 完成</div>
        <div class="mt-1 flex items-baseline gap-2">
          <span class="text-2xl font-extrabold text-emerald-600">{{ stats.today_orders }}</span>
          <span class="text-[11px] text-slate-400">已完成 {{ stats.today_completed }}</span>
        </div>
      </div>
      <div class="rounded-2xl border border-rose-200/70 bg-white p-4 shadow-sm">
        <div class="text-xs font-medium text-slate-500">今日有效金额</div>
        <div class="mt-1 flex items-baseline gap-1">
          <span class="text-xs font-bold text-rose-500">¥</span>
          <span class="text-2xl font-extrabold text-rose-600">{{ stats.today_revenue_yuan.toFixed(2) }}</span>
        </div>
      </div>
    </div>

    <!-- Filter & Search Bar -->
    <div class="flex flex-col gap-3 rounded-2xl bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="tab in statusTabs"
          :key="tab.value"
          type="button"
          class="inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-medium transition"
          :class="
            statusFilter === tab.value
              ? 'bg-indigo-600 text-white shadow-sm'
              : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
          "
          @click="changeFilter(tab.value)"
        >
          <span>{{ tab.label }}</span>
          <span
            v-if="stats && tabCount(tab.value) !== null"
            class="rounded-full px-1.5 py-0.2 text-[10px] font-bold"
            :class="statusFilter === tab.value ? 'bg-white/25 text-white' : 'bg-white text-slate-600'"
          >
            {{ tabCount(tab.value) }}
          </span>
        </button>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <select
          v-model="sourceFilter"
          class="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-indigo-500"
          @change="loadOrders()"
        >
          <option value="all">全部来源 ({{ (stats?.direct_orders || 0) + (stats?.agent_orders || 0) }})</option>
          <option value="direct">总站直营 ({{ stats?.direct_orders || 0 }})</option>
          <option value="agents">全部代理 ({{ stats?.agent_orders || 0 }})</option>
        </select>
        <button
          type="button"
          class="rounded-xl px-3 py-1.5 text-xs font-medium transition"
          :class="
            soundEnabled
              ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
              : 'bg-slate-100 text-slate-500 hover:bg-slate-200'
          "
          title="后台自动轮询发现新订单时播放提示音"
          @click="toggleSound"
        >
          {{ soundEnabled ? "🔔 新单提示音：开" : "🔕 提示音：关" }}
        </button>
        <input
          v-model="searchKeyword"
          type="text"
          placeholder="搜索订单号/转账单号/商品..."
          class="w-44 rounded-xl border border-slate-200 px-3 py-1.5 text-xs outline-none focus:border-indigo-500 sm:w-52"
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

    <div v-if="toastMsg" class="fixed bottom-5 right-5 z-50 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-medium text-white shadow-lg">
      {{ toastMsg }}
    </div>

    <div v-if="loading" class="h-48 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

    <div v-else-if="orders.length === 0" class="rounded-2xl bg-white py-14 text-center text-sm text-slate-400 shadow-sm">
      当前筛选条件下暂无订单
    </div>

    <!-- Orders List -->
    <div v-else class="space-y-4">
      <article
        v-for="(ord, idx) in orders"
        :key="ord.id"
        class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"
      >
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div class="flex flex-wrap items-center gap-2">
            <span
              v-if="statusFilter === 'active'"
              class="rounded-md bg-indigo-600 px-2 py-0.5 text-xs font-bold text-white"
            >
              排队 #{{ idx + 1 }}
            </span>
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
            <span
              v-if="ord.agent_id"
              class="rounded-md bg-violet-50 px-2 py-0.5 text-[11px] font-semibold text-violet-700"
            >
              代理：{{ ord.agent_name_snapshot }} (/s/{{ ord.agent_slug_snapshot }})
            </span>
            <span v-else class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
              直营订单
            </span>
          </div>

          <div class="flex items-center gap-3 text-xs text-slate-500">
            <span>提交：{{ formatLocalTime(ord.created_at) }}</span>
            <span v-if="ord.agent_id" class="text-xs font-semibold text-indigo-700">
              总站成本 ¥{{ ord.cost_total_yuan.toFixed(2) }}
            </span>
            <span class="text-base font-extrabold text-rose-600">
              {{ ord.agent_id ? "代理售 " : "" }}¥{{ ord.total_price_yuan.toFixed(2) }}
            </span>
          </div>
        </div>

        <div class="mt-4 grid gap-4 md:grid-cols-3">
          <!-- Order & Account Info -->
          <div class="space-y-2.5 text-sm md:col-span-2">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-semibold text-slate-900">{{ ord.product_name_snapshot }}</span>
              <span class="text-xs text-slate-500">x {{ ord.quantity }}</span>
              <span class="text-xs text-indigo-600">（当前前方排队 {{ ord.queue.ahead_count }} 单）</span>
            </div>

            <div class="flex items-center gap-2 text-xs">
              <span class="text-slate-500">转账单号：</span>
              <code class="rounded bg-slate-100 px-2 py-0.5 font-mono text-slate-800">{{ ord.trade_no }}</code>
              <button
                type="button"
                class="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-200"
                @click="doCopy(ord.trade_no, '转账单号')"
              >
                复制
              </button>
            </div>

            <!-- Form Entries with 1-click copy -->
            <div class="space-y-1.5 rounded-xl bg-slate-50 p-3">
              <div class="flex items-center justify-between border-b border-slate-200/70 pb-1.5 text-[11px] text-slate-500">
                <span>充值账号与提交凭证</span>
                <button
                  v-if="ord.form_entries?.length"
                  type="button"
                  class="rounded bg-white px-2 py-0.5 font-medium text-indigo-600 ring-1 ring-slate-200 hover:bg-indigo-50"
                  @click="copyAllEntries(ord)"
                >
                  复制全部字段
                </button>
              </div>
              <div
                v-for="entry in ord.form_entries"
                :key="entry.key"
                class="flex items-center justify-between gap-2 text-xs"
              >
                <div class="min-w-0 flex-1">
                  <span class="text-slate-500">{{ entry.label }}：</span>
                  <span class="break-all font-medium text-slate-900">{{ entry.value }}</span>
                  <span v-if="entry.sensitive" class="ml-1 rounded bg-amber-100 px-1 text-[10px] text-amber-800">敏感</span>
                </div>
                <button
                  type="button"
                  class="shrink-0 rounded-md bg-white px-2 py-1 text-[11px] font-medium text-indigo-600 shadow-sm ring-1 ring-slate-200 hover:bg-indigo-50"
                  @click="doCopy(entry.value, entry.label)"
                >
                  一键复制
                </button>
              </div>

              <div v-if="ord.contact_info" class="flex items-center justify-between gap-2 border-t border-slate-200/70 pt-1.5 text-xs">
                <span><span class="text-slate-500">客户联系：</span>{{ ord.contact_info }}</span>
                <button
                  type="button"
                  class="rounded-md bg-white px-2 py-1 text-[11px] text-slate-600 ring-1 ring-slate-200 hover:bg-slate-100"
                  @click="doCopy(ord.contact_info, '联系方式')"
                >
                  复制
                </button>
              </div>
              <div v-if="ord.customer_remark" class="text-xs text-slate-600">
                <span class="text-slate-500">客户留言：</span>{{ ord.customer_remark }}
              </div>
            </div>

            <div v-if="ord.admin_remark" class="rounded-lg bg-indigo-50 px-3 py-2 text-xs text-indigo-900">
              <strong>处理备注：</strong>{{ ord.admin_remark }}
            </div>
          </div>

          <!-- Screenshot Thumbnail -->
          <div class="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-slate-50 p-2">
            <img
              :src="screenshotSrc(ord.screenshot_url)"
              alt="付款截图"
              class="max-h-44 cursor-zoom-in rounded-lg object-contain"
              @click="zoomImg = screenshotSrc(ord.screenshot_url)"
            />
            <span class="mt-1.5 text-[11px] text-slate-400">点击截图放大核验</span>
          </div>
        </div>

        <!-- Action Buttons -->
        <div class="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <div class="flex flex-wrap gap-2">
            <button
              v-if="ord.status === 'pending_verify'"
              type="button"
              class="rounded-xl bg-sky-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-sky-700"
              @click="quickStatus(ord, 'queued')"
            >
              核验通过(入队)
            </button>

            <button
              v-if="['pending_verify', 'queued'].includes(ord.status)"
              type="button"
              class="rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
              @click="quickStatus(ord, 'processing')"
            >
              开始处理
            </button>

            <button
              v-if="['pending_verify', 'queued', 'processing'].includes(ord.status)"
              type="button"
              class="rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
              @click="openRemarkModal(ord, 'completed')"
            >
              标记已完成
            </button>

            <button
              v-if="ord.status !== 'rejected' && ord.status !== 'completed'"
              type="button"
              class="rounded-xl bg-rose-50 px-3.5 py-1.5 text-xs font-semibold text-rose-600 ring-1 ring-rose-200 hover:bg-rose-100"
              @click="openRemarkModal(ord, 'rejected')"
            >
              驳回 / 异常
            </button>

            <button
              type="button"
              class="rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-200"
              @click="openRemarkModal(ord, ord.status)"
            >
              编辑备注
            </button>
          </div>

          <div class="flex items-center gap-2">
            <button
              v-if="!ord.desensitized_at"
              type="button"
              class="rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-100"
              @click="desensitize(ord)"
            >
              立即脱敏清理密码
            </button>
            <span v-else class="text-[11px] text-slate-400">敏感字段已脱敏</span>
          </div>
        </div>
      </article>
    </div>

    <!-- Screenshot Zoom Modal -->
    <div
      v-if="zoomImg"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4"
      @click="zoomImg = ''"
    >
      <button
        type="button"
        class="absolute right-5 top-5 rounded-full bg-white/15 px-3 py-1.5 text-sm font-bold text-white hover:bg-white/30"
        @click.stop="zoomImg = ''"
      >
        × 关闭
      </button>
      <img :src="zoomImg" alt="放大付款截图" class="max-h-[90vh] max-w-[95vw] rounded-xl object-contain" @click.stop />
    </div>

    <!-- Status Remark Modal -->
    <div
      v-if="remarkModal.open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      @click.self="remarkModal.open = false"
    >
      <div class="w-full max-w-md rounded-2xl bg-white p-5 shadow-xl">
        <h3 class="text-base font-bold text-slate-900">
          {{
            remarkModal.targetStatus === "completed"
              ? "完成订单并填写回执"
              : remarkModal.targetStatus === "rejected"
                ? "驳回订单并说明原因"
                : "编辑订单处理备注"
          }}
        </h3>
        <p class="mt-1 text-xs text-slate-500">
          {{
            remarkModal.targetStatus === "rejected"
              ? "驳回后该订单将自动移出排队统计，客户会看到您的说明并引导联系客服微信"
              : "客户将在进度查询页看到此回执备注（选填）"
          }}
        </p>

        <textarea
          v-model="remarkModal.remark"
          rows="3"
          :placeholder="remarkModal.targetStatus === 'rejected' ? '例如：未查到对应收款或截图不完整，请加客服微信核对。' : '例如：已为您续费 1 个月 Plus 会员，请重新登录查看。'"
          class="mt-3 w-full rounded-xl border border-slate-200 p-3 text-sm outline-none focus:border-indigo-500"
        />

        <div class="mt-4 flex justify-end gap-2">
          <button
            type="button"
            class="rounded-xl bg-slate-100 px-4 py-2 text-xs font-medium text-slate-600"
            @click="remarkModal.open = false"
          >
            取消
          </button>
          <button
            type="button"
            class="rounded-xl px-4 py-2 text-xs font-semibold text-white"
            :class="
              remarkModal.targetStatus === 'completed'
                ? 'bg-emerald-600 hover:bg-emerald-700'
                : remarkModal.targetStatus === 'rejected'
                  ? 'bg-rose-600 hover:bg-rose-700'
                  : 'bg-indigo-600 hover:bg-indigo-700'
            "
            @click="confirmRemarkModal"
          >
            确认提交
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, reactive, ref } from "vue";
import { ADMIN_TOKEN_KEY, apiClient, extractErrorMessage } from "../../api/client";
import { copyText, formatLocalTime } from "../../utils/orderStorage";

const statusTabs = [
  { label: "待处理队列", value: "active" },
  { label: "待核验", value: "pending_verify" },
  { label: "排队中", value: "queued" },
  { label: "处理中", value: "processing" },
  { label: "已完成", value: "completed" },
  { label: "已驳回", value: "rejected" },
  { label: "全部订单", value: "all" },
];

const statusFilter = ref("active");
const sourceFilter = ref("all");
const searchKeyword = ref("");
const orders = ref([]);
const stats = ref(null);
const loading = ref(true);
const zoomImg = ref("");
const toastMsg = ref("");
const soundEnabled = ref(false);
const defaultDocTitle = document.title;
let lastPendingCount = null;
let pollTimer = null;

const remarkModal = reactive({
  open: false,
  order: null,
  targetStatus: "completed",
  remark: "",
});

function tabCount(val) {
  if (!stats.value) return null;
  const map = {
    active: stats.value.active_total,
    pending_verify: stats.value.pending_verify,
    queued: stats.value.queued,
    processing: stats.value.processing,
    completed: stats.value.completed,
    rejected: stats.value.rejected,
    all: stats.value.total_orders,
  };
  return map[val] ?? null;
}

function playNewOrderBeep() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    [660, 880].forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.08, now + idx * 0.14);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.14 + 0.18);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + idx * 0.14);
      osc.stop(now + idx * 0.14 + 0.2);
    });
  } catch {
    // Ignore audio context restriction errors
  }
}

function toggleSound() {
  soundEnabled.value = !soundEnabled.value;
  if (soundEnabled.value) {
    playNewOrderBeep();
    showToast("已开启新订单提示音");
  }
}

function showToast(msg) {
  toastMsg.value = msg;
  setTimeout(() => {
    toastMsg.value = "";
  }, 2200);
}

function screenshotSrc(url) {
  const token = localStorage.getItem(ADMIN_TOKEN_KEY) || "";
  return `${url}?token=${encodeURIComponent(token)}`;
}

function statusText(status) {
  const map = {
    pending_verify: "待核验",
    queued: "排队中",
    processing: "处理中",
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

async function doCopy(text, label) {
  const ok = await copyText(text);
  showToast(ok ? `${label}已复制` : "复制失败");
}

async function copyAllEntries(ord) {
  const lines = (ord.form_entries || []).map((e) => `${e.label}: ${e.value}`);
  if (ord.contact_info) lines.push(`联系方式: ${ord.contact_info}`);
  if (ord.customer_remark) lines.push(`客户留言: ${ord.customer_remark}`);
  await doCopy(lines.join("\n"), "全部账号信息");
}

async function loadStats() {
  try {
    const { data } = await apiClient.get("/admin/stats");
    if (
      lastPendingCount !== null &&
      data.pending_verify > lastPendingCount &&
      soundEnabled.value
    ) {
      playNewOrderBeep();
      showToast(`收到新订单！当前有 ${data.pending_verify} 单待核验`);
    }
    lastPendingCount = data.pending_verify;
    stats.value = data;
    document.title =
      data.active_total > 0 ? `(${data.active_total} 待处理) 卡网商家工作台` : defaultDocTitle;
  } catch {
    // Non-fatal if stats fail transiently
  }
}

async function loadOrders(silent = false) {
  if (!silent) loading.value = true;
  try {
    const { data } = await apiClient.get("/admin/orders", {
      params: {
        status_filter: statusFilter.value,
        source: sourceFilter.value,
        q: searchKeyword.value.trim(),
      },
    });
    orders.value = data;
  } catch (err) {
    showToast(extractErrorMessage(err, "加载订单失败"));
  } finally {
    loading.value = false;
  }
}

async function loadAll(silent = false) {
  await Promise.all([loadOrders(silent), loadStats()]);
}

function changeFilter(val) {
  statusFilter.value = val;
  loadOrders();
}

async function quickStatus(ord, nextStatus, remark = ord.admin_remark || "") {
  try {
    await apiClient.patch(`/admin/orders/${ord.id}/status`, {
      status: nextStatus,
      admin_remark: remark,
    });
    showToast("状态与备注已更新");
    await loadAll(true);
  } catch (err) {
    showToast(extractErrorMessage(err, "更新失败"));
  }
}

function openRemarkModal(ord, targetStatus) {
  remarkModal.order = ord;
  remarkModal.targetStatus = targetStatus;
  remarkModal.remark = ord.admin_remark || "";
  remarkModal.open = true;
}

async function confirmRemarkModal() {
  if (!remarkModal.order) return;
  await quickStatus(remarkModal.order, remarkModal.targetStatus, remarkModal.remark);
  remarkModal.open = false;
}

async function desensitize(ord) {
  try {
    await apiClient.post(`/admin/orders/${ord.id}/desensitize`);
    showToast("敏感信息已清理脱敏");
    await loadOrders(true);
  } catch (err) {
    showToast(extractErrorMessage(err, "脱敏失败"));
  }
}

function handleKeydown(e) {
  if (e.key === "Escape") {
    zoomImg.value = "";
    remarkModal.open = false;
  }
}

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
  loadAll();
  pollTimer = setInterval(() => loadAll(true), 20000);
});

onUnmounted(() => {
  window.removeEventListener("keydown", handleKeydown);
  if (pollTimer) clearInterval(pollTimer);
  document.title = defaultDocTitle;
});
</script>
