<template>
  <div class="space-y-4">
    <!-- 顶部操作栏 -->
    <div class="flex flex-col gap-3 rounded-2xl bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 class="text-base font-bold text-slate-900">分销代理团队管理</h2>
        <p class="text-xs text-slate-500">审核代理入驻申请、为代理预充成本余额，并查看各代理销售额与资金流水</p>
      </div>
      <button
        type="button"
        class="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
        @click="openCreateModal"
      >
        + 手动开通代理
      </button>
    </div>

    <!-- 筛选与搜索 -->
    <div class="flex flex-col gap-3 rounded-2xl bg-white p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between">
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="tab in statusTabs"
          :key="tab.value"
          type="button"
          class="rounded-xl px-3 py-1.5 text-xs font-medium transition"
          :class="
            statusFilter === tab.value
              ? 'bg-indigo-600 text-white shadow-sm'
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
          placeholder="搜索代理账号/分站标识/店名/微信..."
          class="w-52 rounded-xl border border-slate-200 px-3 py-1.5 text-xs outline-none focus:border-indigo-500"
          @keyup.enter="loadAgents"
        />
        <button
          type="button"
          class="rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
          @click="loadAgents"
        >
          刷新
        </button>
      </div>
    </div>

    <div
      v-if="toast.text"
      class="fixed bottom-5 right-5 z-50 rounded-xl px-4 py-2.5 text-xs font-medium text-white shadow-lg"
      :class="toast.isError ? 'bg-rose-600' : 'bg-slate-900'"
    >
      {{ toast.text }}
    </div>

    <div v-if="loading" class="h-44 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

    <div v-else-if="agents.length === 0" class="rounded-2xl bg-white py-14 text-center text-sm text-slate-400 shadow-sm">
      暂无符合条件的代理记录
    </div>

    <!-- 代理列表 -->
    <div v-else class="grid gap-4 md:grid-cols-2">
      <article
        v-for="ag in agents"
        :key="ag.id"
        class="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"
      >
        <div>
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <h3 class="text-base font-bold text-slate-900">{{ ag.shop_name }}</h3>
              <span class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold" :class="statusBadgeClass(ag.status)">
                {{ statusLabel(ag.status) }}
              </span>
            </div>
            <span class="font-mono text-xs text-slate-500">@{{ ag.username }}</span>
          </div>

          <div class="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-600">
            <span>分站路径：</span>
            <code class="rounded bg-slate-100 px-2 py-0.5 font-mono text-indigo-700">/s/{{ ag.slug }}</code>
            <button
              type="button"
              class="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-slate-200"
              @click="copyShopLink(ag.slug)"
            >
              复制链接
            </button>
            <span v-if="ag.contact_wechat" class="text-slate-500">· 微信：{{ ag.contact_wechat }}</span>
          </div>

          <div v-if="ag.apply_remark" class="mt-2 rounded-lg bg-slate-50 px-3 py-1.5 text-xs text-slate-600">
            申请备注：{{ ag.apply_remark }}
          </div>
          <div v-if="ag.review_remark" class="mt-1.5 rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
            审核/管理备注：{{ ag.review_remark }}
          </div>

          <!-- 代理账务指标 -->
          <div class="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-3 text-center">
            <div>
              <div class="text-[11px] text-slate-400">可用预充余额</div>
              <div class="mt-0.5 text-sm font-extrabold text-emerald-600">¥{{ ag.balance_yuan.toFixed(2) }}</div>
            </div>
            <div>
              <div class="text-[11px] text-slate-400">累计订单 / 销售额</div>
              <div class="mt-0.5 text-xs font-bold text-slate-800">
                {{ ag.total_orders }} 单 · ¥{{ ag.total_sales_yuan.toFixed(2) }}
              </div>
            </div>
            <div>
              <div class="text-[11px] text-slate-400">总站结算成本</div>
              <div class="mt-0.5 text-sm font-bold text-indigo-600">¥{{ ag.total_cost_yuan.toFixed(2) }}</div>
            </div>
          </div>
        </div>

        <div class="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <div class="flex flex-wrap gap-1.5">
            <button
              v-if="ag.status === 'pending'"
              type="button"
              class="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
              @click="updateStatus(ag, 'active', '审核通过')"
            >
              通过审核
            </button>
            <button
              v-if="ag.status === 'pending'"
              type="button"
              class="rounded-lg bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-100"
              @click="rejectWithPrompt(ag)"
            >
              拒绝申请
            </button>
            <button
              v-if="ag.status === 'active'"
              type="button"
              class="rounded-lg bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-700 hover:bg-amber-100"
              @click="updateStatus(ag, 'disabled', '管理员停用')"
            >
              停用代理
            </button>
            <button
              v-if="ag.status === 'disabled' || ag.status === 'rejected'"
              type="button"
              class="rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
              @click="updateStatus(ag, 'active', '重新开通')"
            >
              重新开通
            </button>
          </div>

          <div class="flex flex-wrap gap-1.5">
            <button
              type="button"
              class="rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
              @click="openBalanceModal(ag)"
            >
              充值 / 调账
            </button>
            <button
              type="button"
              class="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
              @click="openLogsModal(ag)"
            >
              资金流水
            </button>
          </div>
        </div>
      </article>
    </div>

    <!-- 手动新增代理弹窗 -->
    <div
      v-if="createModal.open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      @click.self="createModal.open = false"
    >
      <div class="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
        <h3 class="text-base font-bold text-slate-900">手动开通代理账号</h3>
        <form class="mt-4 space-y-3" @submit.prevent="submitCreateAgent">
          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">登录账号 *</label>
              <input v-model="createModal.username" type="text" required minlength="3" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">分站标识 *</label>
              <input v-model="createModal.slug" type="text" required minlength="2" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-mono" />
            </div>
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">分站店铺名称 *</label>
            <input v-model="createModal.shop_name" type="text" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">初始登录密码 *</label>
              <input v-model="createModal.password" type="password" required minlength="6" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">初始预充余额（元）</label>
              <input v-model.number="createModal.initialBalanceYuan" type="number" step="0.01" min="0" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">微信号</label>
            <input v-model="createModal.contact_wechat" type="text" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
          </div>
          <p v-if="createModal.error" class="text-xs font-medium text-rose-600">{{ createModal.error }}</p>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" class="rounded-xl bg-slate-100 px-4 py-2 text-xs font-medium text-slate-600" @click="createModal.open = false">
              取消
            </button>
            <button type="submit" class="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
              确认开通
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- 充值 / 调账弹窗 -->
    <div
      v-if="balanceModal.open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      @click.self="balanceModal.open = false"
    >
      <div class="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl">
        <h3 class="text-base font-bold text-slate-900">
          余额充值 / 调账 · {{ balanceModal.agent?.shop_name }}
        </h3>
        <p class="mt-1 text-xs text-slate-500">
          当前余额：<strong>¥{{ balanceModal.agent?.balance_yuan.toFixed(2) }}</strong>。正数表示充值加款，负数表示扣减调整。
        </p>
        <form class="mt-4 space-y-3" @submit.prevent="submitBalanceAdjust">
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">变动金额（元） *</label>
            <input
              v-model.number="balanceModal.amountYuan"
              type="number"
              step="0.01"
              required
              placeholder="例如: 500 或 -50"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-bold"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">备注说明</label>
            <input
              v-model="balanceModal.remark"
              type="text"
              placeholder="例如：微信收款 ¥500 加款"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
            />
          </div>
          <p v-if="balanceModal.error" class="text-xs font-medium text-rose-600">{{ balanceModal.error }}</p>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" class="rounded-xl bg-slate-100 px-4 py-2 text-xs font-medium text-slate-600" @click="balanceModal.open = false">
              取消
            </button>
            <button type="submit" class="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
              确认入账
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- 资金流水弹窗 -->
    <div
      v-if="logsModal.open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4"
      @click.self="logsModal.open = false"
    >
      <div class="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div class="flex items-center justify-between border-b border-slate-100 pb-3">
          <h3 class="text-base font-bold text-slate-900">
            资金流水 · {{ logsModal.agent?.shop_name }}
          </h3>
          <button type="button" class="text-xs text-slate-400 hover:text-slate-600" @click="logsModal.open = false">关闭</button>
        </div>

        <div v-if="logsModal.loading" class="py-10 text-center text-xs text-slate-400">加载中...</div>
        <div v-else-if="logsModal.items.length === 0" class="py-10 text-center text-xs text-slate-400">暂无资金变动流水</div>
        <table v-else class="mt-3 w-full text-left text-xs">
          <thead>
            <tr class="border-b border-slate-100 text-slate-400">
              <th class="py-2 pr-3">时间</th>
              <th class="py-2 pr-3">类型</th>
              <th class="py-2 pr-3">变动</th>
              <th class="py-2 pr-3">余额</th>
              <th class="py-2">说明</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="l in logsModal.items" :key="l.id">
              <td class="py-2 pr-3 text-slate-500">{{ formatLocalTime(l.created_at) }}</td>
              <td class="py-2 pr-3 font-medium">{{ actionLabel(l.action_type) }}</td>
              <td class="py-2 pr-3 font-bold" :class="l.change_cents >= 0 ? 'text-emerald-600' : 'text-rose-600'">
                {{ l.change_cents >= 0 ? "+" : "" }}¥{{ l.change_yuan.toFixed(2) }}
              </td>
              <td class="py-2 pr-3">¥{{ l.balance_after_yuan.toFixed(2) }}</td>
              <td class="py-2 text-slate-500">{{ l.remark }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { apiClient, extractErrorMessage } from "../../api/client";
import { copyText, formatLocalTime } from "../../utils/orderStorage";

const statusTabs = [
  { label: "全部代理", value: "all" },
  { label: "待审核", value: "pending" },
  { label: "已开通", value: "active" },
  { label: "已停用", value: "disabled" },
  { label: "已拒绝", value: "rejected" },
];

const statusFilter = ref("all");
const searchKeyword = ref("");
const agents = ref([]);
const loading = ref(true);
const toast = ref({ text: "", isError: false });

const createModal = reactive({
  open: false,
  username: "",
  password: "",
  slug: "",
  shop_name: "",
  contact_wechat: "",
  initialBalanceYuan: 0,
  error: "",
});

const balanceModal = reactive({
  open: false,
  agent: null,
  amountYuan: 100,
  remark: "",
  error: "",
});

const logsModal = reactive({
  open: false,
  agent: null,
  loading: false,
  items: [],
});

function showToast(text, isError = false) {
  toast.value = { text, isError };
  setTimeout(() => {
    toast.value = { text: "", isError: false };
  }, 2400);
}

function statusLabel(st) {
  return { pending: "待审核", active: "已开通", disabled: "已停用", rejected: "已拒绝" }[st] || st;
}

function statusBadgeClass(st) {
  return (
    {
      pending: "bg-amber-50 text-amber-700",
      active: "bg-emerald-50 text-emerald-700",
      disabled: "bg-slate-200 text-slate-600",
      rejected: "bg-rose-50 text-rose-600",
    }[st] || "bg-slate-100 text-slate-600"
  );
}

function actionLabel(t) {
  return (
    {
      topup: "总站加款",
      adjust: "余额调整",
      order_deduct: "下单扣成本",
      order_refund: "驳回退回成本",
    }[t] || t
  );
}

async function copyShopLink(slug) {
  const ok = await copyText(`${window.location.origin}/s/${slug}`);
  showToast(ok ? "代理分站链接已复制" : "复制失败", !ok);
}

async function loadAgents() {
  loading.value = true;
  try {
    const { data } = await apiClient.get("/admin/agents", {
      params: { status_filter: statusFilter.value, q: searchKeyword.value.trim() },
    });
    agents.value = data;
  } catch (err) {
    showToast(extractErrorMessage(err, "加载代理列表失败"), true);
  } finally {
    loading.value = false;
  }
}

function changeFilter(val) {
  statusFilter.value = val;
  loadAgents();
}

async function updateStatus(ag, nextStatus, defaultRemark = "") {
  try {
    await apiClient.patch(`/admin/agents/${ag.id}/status`, {
      status: nextStatus,
      review_remark: defaultRemark,
    });
    showToast("代理状态已更新");
    await loadAgents();
  } catch (err) {
    showToast(extractErrorMessage(err, "更新状态失败"), true);
  }
}

async function rejectWithPrompt(ag) {
  const reason = window.prompt(`请输入拒绝「${ag.shop_name}」的原因（选填）：`, "暂不符合入驻要求");
  if (reason === null) return;
  await updateStatus(ag, "rejected", reason);
}

function openCreateModal() {
  Object.assign(createModal, {
    open: true,
    username: "",
    password: "",
    slug: "",
    shop_name: "",
    contact_wechat: "",
    initialBalanceYuan: 0,
    error: "",
  });
}

async function submitCreateAgent() {
  createModal.error = "";
  try {
    await apiClient.post("/admin/agents", {
      username: createModal.username.trim(),
      password: createModal.password,
      slug: createModal.slug.trim().toLowerCase(),
      shop_name: createModal.shop_name.trim(),
      contact_wechat: createModal.contact_wechat.trim(),
      initial_balance_cents: Math.round(Number(createModal.initialBalanceYuan || 0) * 100),
      status: "active",
    });
    createModal.open = false;
    showToast("代理已成功开通");
    await loadAgents();
  } catch (err) {
    createModal.error = extractErrorMessage(err, "开通失败");
  }
}

function openBalanceModal(ag) {
  balanceModal.agent = ag;
  balanceModal.amountYuan = 100;
  balanceModal.remark = "";
  balanceModal.error = "";
  balanceModal.open = true;
}

async function submitBalanceAdjust() {
  if (!balanceModal.agent) return;
  balanceModal.error = "";
  const cents = Math.round(Number(balanceModal.amountYuan) * 100);
  if (!cents) {
    balanceModal.error = "请输入非 0 的金额";
    return;
  }
  try {
    await apiClient.post(`/admin/agents/${balanceModal.agent.id}/balance`, {
      change_cents: cents,
      action_type: cents > 0 ? "topup" : "adjust",
      remark: balanceModal.remark.trim(),
    });
    balanceModal.open = false;
    showToast("余额入账成功");
    await loadAgents();
  } catch (err) {
    balanceModal.error = extractErrorMessage(err, "入账失败");
  }
}

async function openLogsModal(ag) {
  logsModal.agent = ag;
  logsModal.items = [];
  logsModal.loading = true;
  logsModal.open = true;
  try {
    const { data } = await apiClient.get(`/admin/agents/${ag.id}/balance-logs`);
    logsModal.items = data;
  } catch (err) {
    showToast(extractErrorMessage(err, "加载流水失败"), true);
  } finally {
    logsModal.loading = false;
  }
}

onMounted(loadAgents);
</script>
