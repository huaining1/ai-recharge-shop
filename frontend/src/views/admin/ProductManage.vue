<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between rounded-2xl bg-white p-4 shadow-sm">
      <div>
        <h2 class="text-base font-bold text-slate-900">商品与表单管理</h2>
        <p class="text-xs text-slate-500">支持自定义每个 AI 产品需要客户提交的账号字段及单笔预估耗时</p>
      </div>
      <button
        type="button"
        class="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
        @click="openCreate"
      >
        + 上架新商品
      </button>
    </div>

    <div v-if="toastMsg" class="fixed bottom-5 right-5 z-50 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-medium text-white shadow-lg">
      {{ toastMsg }}
    </div>

    <div v-if="loading" class="h-44 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

    <div v-else class="grid gap-4 md:grid-cols-2">
      <article
        v-for="prod in products"
        :key="prod.id"
        class="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"
      >
        <div>
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                {{ prod.category }}
              </span>
              <span
                class="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                :class="prod.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-200 text-slate-500'"
              >
                {{ prod.is_active ? "已上架" : "已下架" }}
              </span>
            </div>
            <span class="text-lg font-extrabold text-rose-600">¥{{ prod.price_yuan.toFixed(2) }}</span>
          </div>

          <h3 class="mt-2.5 text-base font-bold text-slate-900">{{ prod.name }}</h3>
          <p class="mt-1 text-xs text-slate-500">{{ prod.description }}</p>

          <div class="mt-3 flex flex-wrap gap-1.5">
            <span class="rounded bg-indigo-50 px-2 py-0.5 text-[11px] text-indigo-700">
              预估 {{ prod.estimated_minutes }} 分钟
            </span>
            <span class="rounded bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
              已售：{{ prod.sold_count ?? 0 }}
            </span>
            <span class="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
              库存：{{ prod.stock === -1 ? "不限量" : prod.stock }}
            </span>
            <span class="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
              表单字段：{{ prod.form_fields?.length || 0 }} 个
            </span>
          </div>
        </div>

        <div class="mt-4 flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
          <button
            type="button"
            class="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
            @click="toggleActive(prod)"
          >
            {{ prod.is_active ? "下架" : "上架" }}
          </button>
          <button
            type="button"
            class="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
            @click="duplicateProduct(prod)"
          >
            复制商品
          </button>
          <button
            type="button"
            class="rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
            @click="openEdit(prod)"
          >
            编辑
          </button>
          <button
            type="button"
            class="rounded-lg bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-100"
            @click="removeProduct(prod)"
          >
            删除
          </button>
        </div>
      </article>
    </div>

    <!-- Product Editor Modal -->
    <div
      v-if="modalOpen"
      class="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/60 p-4"
      @click.self="modalOpen = false"
    >
      <div class="my-8 w-full max-w-2xl rounded-2xl bg-white p-6 shadow-2xl">
        <h3 class="text-base font-bold text-slate-900">
          {{ editingId ? "编辑商品" : "上架新商品" }}
        </h3>

        <form class="mt-4 space-y-4" @submit.prevent="saveProduct">
          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">商品名称 *</label>
              <input v-model="form.name" type="text" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">分类</label>
              <input v-model="form.category" type="text" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">售价 / 代理成本价（元） *</label>
              <input v-model.number="form.priceYuan" type="number" step="0.01" min="0.01" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">单笔预估耗时（分钟）</label>
              <input v-model.number="form.estimated_minutes" type="number" min="1" required class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">角标标签（如 热销）</label>
              <input v-model="form.badge" type="text" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">库存（-1 表示不限量）</label>
              <input v-model.number="form.stock" type="number" min="-1" class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs font-medium text-slate-600">已售出数量（新建留空自动随机 50~100）</label>
              <input
                v-model="form.sold_count"
                type="number"
                min="0"
                placeholder="留空则首次随机生成 50~100"
                class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div>
            <label class="mb-1 block text-xs font-medium text-slate-600">商品说明</label>
            <textarea v-model="form.description" rows="2" class="w-full rounded-xl border border-slate-200 p-3 text-sm" />
          </div>

          <div class="flex items-center gap-6 text-xs">
            <label class="inline-flex items-center gap-2 font-medium text-slate-700">
              <input v-model="form.is_active" type="checkbox" class="rounded text-indigo-600" />
              立即上架销售
            </label>
            <label class="inline-flex items-center gap-2 font-medium text-slate-700">
              排序权重（越小越靠前）：
              <input v-model.number="form.sort_order" type="number" class="w-20 rounded-lg border border-slate-200 px-2 py-1" />
            </label>
          </div>

          <!-- Dynamic Form Builder -->
          <div class="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold text-slate-700">客户需填写的账号表单字段</span>
              <button
                type="button"
                class="rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-indigo-600 ring-1 ring-indigo-200 hover:bg-indigo-50"
                @click="addField"
              >
                + 添加字段
              </button>
            </div>

            <div class="mt-2.5 space-y-2">
              <div
                v-for="(field, idx) in form.form_fields"
                :key="idx"
                class="grid grid-cols-12 items-center gap-2 rounded-lg bg-white p-2 text-xs shadow-sm"
              >
                <input
                  v-model="field.key"
                  type="text"
                  placeholder="英文key"
                  required
                  class="col-span-2 rounded border border-slate-200 px-2 py-1 font-mono"
                />
                <input
                  v-model="field.label"
                  type="text"
                  placeholder="显示名称"
                  required
                  class="col-span-3 rounded border border-slate-200 px-2 py-1"
                />
                <select v-model="field.type" class="col-span-2 rounded border border-slate-200 px-1.5 py-1">
                  <option value="text">单行文本</option>
                  <option value="password">密码框</option>
                  <option value="textarea">多行文本</option>
                </select>
                <input
                  v-model="field.placeholder"
                  type="text"
                  placeholder="输入提示"
                  class="col-span-2 rounded border border-slate-200 px-2 py-1"
                />
                <label class="col-span-1 flex items-center justify-center gap-1" title="是否必填">
                  <input v-model="field.required" type="checkbox" />
                  <span>必填</span>
                </label>
                <label class="col-span-1 flex items-center justify-center gap-1" title="敏感字段（查单隐藏且支持脱敏）">
                  <input v-model="field.sensitive" type="checkbox" />
                  <span>敏感</span>
                </label>
                <button
                  type="button"
                  class="col-span-1 text-center font-bold text-rose-500 hover:text-rose-700"
                  @click="form.form_fields.splice(idx, 1)"
                >
                  ×
                </button>
              </div>
            </div>
          </div>

          <p v-if="formError" class="text-xs font-medium text-rose-600">{{ formError }}</p>

          <div class="flex justify-end gap-2 pt-2">
            <button type="button" class="rounded-xl bg-slate-100 px-4 py-2 text-xs font-medium text-slate-600" @click="modalOpen = false">
              取消
            </button>
            <button type="submit" class="rounded-xl bg-indigo-600 px-5 py-2 text-xs font-semibold text-white hover:bg-indigo-700">
              保存商品
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { apiClient, extractErrorMessage } from "../../api/client";

const loading = ref(true);
const products = ref([]);
const modalOpen = ref(false);
const editingId = ref(null);
const formError = ref("");
const toastMsg = ref("");

function showToast(msg) {
  toastMsg.value = msg;
  setTimeout(() => {
    toastMsg.value = "";
  }, 2400);
}

const form = reactive({
  name: "",
  category: "AI 会员代充",
  badge: "",
  description: "",
  priceYuan: 100,
  stock: -1,
  sold_count: null,
  estimated_minutes: 5,
  sort_order: 10,
  is_active: true,
  form_fields: [],
});

async function loadProducts() {
  loading.value = true;
  try {
    const { data } = await apiClient.get("/admin/products");
    products.value = data;
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  formError.value = "";
  Object.assign(form, {
    name: "",
    category: "AI 会员代充",
    badge: "",
    description: "",
    priceYuan: 100,
    stock: -1,
    sold_count: null,
    estimated_minutes: 5,
    sort_order: 10,
    is_active: true,
    form_fields: [
      { key: "account", label: "充值账号 / 邮箱", type: "text", required: true, sensitive: false, placeholder: "请输入充值账号" },
    ],
  });
  modalOpen.value = true;
}

function openEdit(prod) {
  editingId.value = prod.id;
  formError.value = "";
  Object.assign(form, {
    name: prod.name,
    category: prod.category,
    badge: prod.badge,
    description: prod.description,
    priceYuan: prod.price_yuan,
    stock: prod.stock,
    sold_count: prod.sold_count ?? 0,
    estimated_minutes: prod.estimated_minutes,
    sort_order: prod.sort_order,
    is_active: prod.is_active,
    form_fields: (prod.form_fields || []).map((f) => ({ ...f })),
  });
  modalOpen.value = true;
}

function duplicateProduct(prod) {
  editingId.value = null;
  formError.value = "";
  Object.assign(form, {
    name: `${prod.name} (副本)`,
    category: prod.category,
    badge: prod.badge,
    description: prod.description,
    priceYuan: prod.price_yuan,
    stock: prod.stock,
    sold_count: null,
    estimated_minutes: prod.estimated_minutes,
    sort_order: prod.sort_order + 5,
    is_active: prod.is_active,
    form_fields: (prod.form_fields || []).map((f) => ({ ...f })),
  });
  modalOpen.value = true;
}

function addField() {
  const n = form.form_fields.length + 1;
  form.form_fields.push({
    key: `field_${n}`,
    label: `补充信息 ${n}`,
    type: "text",
    required: false,
    sensitive: false,
    placeholder: "",
  });
}

async function saveProduct() {
  formError.value = "";
  const rawSold = form.sold_count;
  // 新建或复制商品时若留空已售数量，不传该字段，由后端自动随机生成 50~100
  const hasSoldInput = rawSold !== null && rawSold !== "" && rawSold !== undefined;
  const payload = {
    name: form.name,
    category: form.category,
    badge: form.badge,
    description: form.description,
    price_cents: Math.round(Number(form.priceYuan) * 100),
    stock: Number(form.stock),
    estimated_minutes: Number(form.estimated_minutes),
    sort_order: Number(form.sort_order),
    is_active: form.is_active,
    form_fields: form.form_fields,
  };
  if (hasSoldInput) {
    payload.sold_count = Number(rawSold);
  }

  try {
    if (editingId.value) {
      await apiClient.put(`/admin/products/${editingId.value}`, payload);
      showToast("商品已更新");
    } else {
      await apiClient.post("/admin/products", payload);
      showToast("新商品已上架");
    }
    modalOpen.value = false;
    await loadProducts();
  } catch (err) {
    formError.value = extractErrorMessage(err, "保存商品失败");
  }
}

async function toggleActive(prod) {
  try {
    await apiClient.put(`/admin/products/${prod.id}`, { is_active: !prod.is_active });
    showToast(prod.is_active ? "商品已下架" : "商品已上架");
    await loadProducts();
  } catch (err) {
    showToast(extractErrorMessage(err, "操作失败"));
  }
}

async function removeProduct(prod) {
  if (!window.confirm(`确定删除商品「${prod.name}」吗？历史订单快照不会受影响。`)) return;
  try {
    await apiClient.delete(`/admin/products/${prod.id}`);
    showToast("商品已删除");
    await loadProducts();
  } catch (err) {
    showToast(extractErrorMessage(err, "删除失败"));
  }
}

onMounted(loadProducts);
</script>
