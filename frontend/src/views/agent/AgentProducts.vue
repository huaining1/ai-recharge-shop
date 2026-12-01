<template>
  <div class="space-y-4">
    <div class="rounded-2xl bg-white p-4 shadow-sm">
      <h2 class="text-base font-bold text-slate-900">分站商品与自由定价管理</h2>
      <p class="mt-1 text-xs text-slate-500">
        每件商品的<strong>结算成本固定为总站设定的供货价</strong>；您可以在自己分站自由设定零售价（支持加价赚取差价，或低于成本价做活动引流），也可控制单个商品是否在您的分站展示。
      </p>
    </div>

    <div
      v-if="toast.text"
      class="fixed bottom-5 right-5 z-50 rounded-xl px-4 py-2.5 text-xs font-medium text-white shadow-lg"
      :class="toast.isError ? 'bg-rose-600' : 'bg-slate-900'"
    >
      {{ toast.text }}
    </div>

    <div v-if="loading" class="h-44 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

    <div v-else class="grid gap-4 md:grid-cols-2">
      <article
        v-for="item in items"
        :key="item.product_id"
        class="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"
      >
        <div>
          <div class="flex items-center justify-between gap-2">
            <span class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
              {{ item.category }}
            </span>
            <label class="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium">
              <input v-model="item.editEnabled" type="checkbox" class="rounded text-emerald-600" />
              <span :class="item.editEnabled ? 'text-emerald-700' : 'text-slate-400'">
                {{ item.editEnabled ? "分站已上架" : "分站已隐藏" }}
              </span>
            </label>
          </div>

          <h3 class="mt-2.5 text-base font-bold text-slate-900">{{ item.name }}</h3>
          <p class="mt-1 text-xs text-slate-500">{{ item.description }}</p>

          <div class="mt-3 flex flex-wrap gap-2 text-xs">
            <span class="rounded-lg bg-slate-100 px-2.5 py-1 text-slate-700">
              总站成本价：<strong>¥{{ item.cost_yuan.toFixed(2) }}</strong>
            </span>
            <span class="rounded-lg bg-amber-50 px-2.5 py-1 text-amber-700">
              累计已售 {{ item.sold_count }}
            </span>
            <span class="rounded-lg bg-slate-100 px-2.5 py-1 text-slate-600">
              库存：{{ item.stock === -1 ? "充足" : item.stock }}
            </span>
          </div>
        </div>

        <div class="mt-4 space-y-3 border-t border-slate-100 pt-4">
          <div class="flex items-end gap-3">
            <div class="flex-1">
              <label class="mb-1 block text-xs font-medium text-slate-600">我的分站售价（元）</label>
              <input
                v-model.number="item.editPriceYuan"
                type="number"
                step="0.01"
                min="0.01"
                class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm font-bold text-slate-900 outline-none focus:border-emerald-500"
              />
            </div>

            <div class="text-right">
              <div class="text-[11px] text-slate-400">单笔预计利润</div>
              <div
                class="text-base font-extrabold"
                :class="previewProfit(item) >= 0 ? 'text-emerald-600' : 'text-amber-600'"
              >
                {{ previewProfit(item) >= 0 ? "+" : "" }}¥{{ previewProfit(item).toFixed(2) }}
              </div>
            </div>
          </div>

          <p v-if="previewProfit(item) < 0" class="text-[11px] font-medium text-amber-600">
            提示：当前定价低于总站成本价，每成交一单将亏损 ¥{{ Math.abs(previewProfit(item)).toFixed(2) }}（仍允许保存）。
          </p>

          <div class="flex items-center justify-end gap-2">
            <button
              type="button"
              class="rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-200"
              @click="item.editPriceYuan = item.cost_yuan"
            >
              恢复成本价
            </button>
            <button
              type="button"
              :disabled="item.saving"
              class="rounded-xl bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
              @click="saveItem(item)"
            >
              {{ item.saving ? "保存中..." : "保存定价" }}
            </button>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { apiClient, extractErrorMessage } from "../../api/client";

const loading = ref(true);
const items = ref([]);
const toast = ref({ text: "", isError: false });

function showToast(text, isError = false) {
  toast.value = { text, isError };
  setTimeout(() => {
    toast.value = { text: "", isError: false };
  }, 2400);
}

function previewProfit(item) {
  const sale = Number(item.editPriceYuan || 0);
  return sale - item.cost_yuan;
}

async function loadProducts() {
  loading.value = true;
  try {
    const { data } = await apiClient.get("/agent/products");
    items.value = data.map((p) => ({
      ...p,
      editPriceYuan: p.sale_price_yuan,
      editEnabled: p.is_enabled,
      saving: false,
    }));
  } catch (err) {
    showToast(extractErrorMessage(err, "加载商品失败"), true);
  } finally {
    loading.value = false;
  }
}

async function saveItem(item) {
  const priceCents = Math.round(Number(item.editPriceYuan) * 100);
  if (!priceCents || priceCents <= 0) {
    showToast("请输入大于 0 的有效售价", true);
    return;
  }
  item.saving = true;
  try {
    const { data } = await apiClient.put(`/agent/products/${item.product_id}`, {
      sale_price_cents: priceCents,
      is_enabled: item.editEnabled,
    });
    Object.assign(item, data, {
      editPriceYuan: data.sale_price_yuan,
      editEnabled: data.is_enabled,
    });
    showToast(`「${item.name}」分站定价已保存`);
  } catch (err) {
    showToast(extractErrorMessage(err, "保存定价失败"), true);
  } finally {
    item.saving = false;
  }
}

onMounted(loadProducts);
</script>
