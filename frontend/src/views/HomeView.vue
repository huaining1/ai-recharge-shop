<template>
  <div class="min-h-screen bg-slate-50 pb-20">
    <!-- Top Header -->
    <header class="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur">
      <div class="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
        <div class="flex items-center gap-2.5">
          <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <Sparkles class="h-5 w-5" />
          </div>
          <div>
            <div class="flex items-center gap-2">
              <h1 class="text-base font-bold text-slate-900 sm:text-lg">
                {{ overview?.shop_name || "AI 极速充值小站" }}
              </h1>
              <span
                v-if="overview"
                class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium"
                :class="overview.is_open ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'"
              >
                <span
                  class="h-1.5 w-1.5 rounded-full"
                  :class="overview.is_open ? 'bg-emerald-500' : 'bg-amber-500'"
                />
                {{ overview.is_open ? "营业接单中" : "休息中" }}
              </span>
            </div>
            <p v-if="overview?.business_hours_text" class="text-[11px] text-slate-500">
              营业时间：{{ overview.business_hours_text }}
            </p>
          </div>
        </div>

        <div class="flex items-center gap-2">
          <router-link
            :to="trackPath"
            class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 sm:text-sm"
          >
            <Search class="h-4 w-4 text-indigo-600" />
            <span>查进度</span>
          </router-link>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm hover:bg-emerald-700 sm:text-sm"
            @click="csModalOpen = true"
          >
            <MessageCircle class="h-4 w-4" />
            <span>客服微信</span>
          </button>
        </div>
      </div>
    </header>

    <main class="mx-auto max-w-5xl px-4 pt-5">
      <!-- Shop Status & Live Queue Overview -->
      <section class="rounded-2xl bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-600 p-5 text-white shadow-lg">
        <div class="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div class="space-y-1.5">
            <div class="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-medium">
              <ShieldCheck class="h-3.5 w-3.5" />
              <span>人工官方渠道代充 · 排队透明可查</span>
            </div>
            <p class="text-sm leading-relaxed text-indigo-50">
              {{ overview?.announcement || "选择所需 AI 产品扫码付款后提交核验表单，即可查看当前前方排队单数与预计时间。" }}
            </p>
          </div>

          <div class="shrink-0 rounded-xl bg-white/15 px-4 py-3 backdrop-blur-sm sm:min-w-[220px]">
            <div class="text-xs text-indigo-100">当前实时排队状态</div>
            <div class="mt-1 flex items-baseline gap-2">
              <span class="text-2xl font-bold">{{ overview?.active_queue_count ?? 0 }}</span>
              <span class="text-xs text-indigo-100">单等待处理</span>
            </div>
            <div class="mt-1 text-xs text-indigo-100">
              <template v-if="overview?.is_open !== false">
                现在下单预计约
                <strong class="text-white">{{ overview?.new_order_eta_min ?? 3 }} ~ {{ overview?.new_order_eta_max ?? 8 }} 分钟</strong>
              </template>
              <template v-else>
                当前非营业时间，恢复营业后按序处理
              </template>
            </div>
          </div>
        </div>
      </section>

      <!-- How it works mini strip -->
      <section class="mt-4 grid grid-cols-3 gap-2.5 text-center text-xs sm:gap-3">
        <div class="rounded-xl border border-slate-200/80 bg-white px-3 py-2.5 shadow-sm">
          <div class="font-semibold text-indigo-600">1. 选品扫码付款</div>
          <div class="mt-0.5 text-[11px] text-slate-500">支持支付宝 / 微信收款码</div>
        </div>
        <div class="rounded-xl border border-slate-200/80 bg-white px-3 py-2.5 shadow-sm">
          <div class="font-semibold text-indigo-600">2. 传截图填账号</div>
          <div class="mt-0.5 text-[11px] text-slate-500">隐私加密保存且支持脱敏</div>
        </div>
        <div class="rounded-xl border border-slate-200/80 bg-white px-3 py-2.5 shadow-sm">
          <div class="font-semibold text-indigo-600">3. 实时查排队</div>
          <div class="mt-0.5 text-[11px] text-slate-500">随时查看前方单数与进度</div>
        </div>
      </section>

      <!-- Load Error Banner -->
      <section
        v-if="loadError"
        class="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700"
      >
        <span>{{ loadError }}</span>
        <button
          type="button"
          class="rounded-lg bg-rose-600 px-3 py-1 font-medium text-white hover:bg-rose-700"
          @click="loadStoreData"
        >
          重新加载
        </button>
      </section>

      <!-- 代理分站额度不足提示 -->
      <section
        v-if="agentSlug && overview && !overview.can_accept_orders"
        class="mt-4 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800"
      >
        提示：当前分站可用发货额度暂不足，建议先点击右上角「客服微信」联系店主后再付款下单。
      </section>

      <!-- Recent Orders Quick Banner -->
      <section
        v-if="recentOrders.length > 0"
        class="mt-4 rounded-2xl border border-indigo-100 bg-indigo-50/70 p-3.5"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2 text-xs font-medium text-indigo-900">
            <Clock class="h-4 w-4 text-indigo-600" />
            <span>您最近提交的订单（点击快速查看实时排队）：</span>
          </div>
          <div class="flex flex-wrap gap-2">
            <router-link
              v-for="ord in recentOrders.slice(0, 3)"
              :key="ord.order_no"
              :to="{ path: trackPath, query: { order_no: ord.order_no, token: ord.query_token } }"
              class="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-indigo-700 shadow-sm ring-1 ring-indigo-200 hover:bg-indigo-600 hover:text-white"
            >
              <span>{{ ord.product_name }}</span>
              <span class="text-[11px] opacity-75">#{{ ord.order_no.slice(-6) }}</span>
            </router-link>
          </div>
        </div>
      </section>

      <!-- Filter Bar -->
      <section class="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex flex-wrap gap-2">
          <button
            v-for="cat in categories"
            :key="cat"
            type="button"
            class="rounded-full px-3.5 py-1.5 text-xs font-medium transition sm:text-sm"
            :class="
              selectedCategory === cat
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-100'
            "
            @click="selectedCategory = cat"
          >
            {{ cat }}
          </button>
        </div>

        <div class="relative w-full sm:w-64">
          <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            v-model="keyword"
            type="text"
            placeholder="搜索 AI 充值产品..."
            class="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </div>
      </section>

      <!-- Products Grid -->
      <section class="mt-5">
        <div v-if="loading" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div v-for="i in 3" :key="i" class="h-48 animate-pulse rounded-2xl bg-white p-5 shadow-sm" />
        </div>

        <div
          v-else-if="filteredProducts.length === 0"
          class="rounded-2xl border border-slate-200 bg-white py-14 text-center text-sm text-slate-500"
        >
          暂无符合条件的充值商品
        </div>

        <div v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <article
            v-for="product in filteredProducts"
            :key="product.id"
            class="flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
          >
            <div>
              <div class="flex items-center justify-between gap-2">
                <span class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                  {{ product.category }}
                </span>
                <span
                  v-if="product.badge"
                  class="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-600"
                >
                  {{ product.badge }}
                </span>
              </div>

              <h2 class="mt-3 text-base font-bold text-slate-900">{{ product.name }}</h2>
              <p class="mt-1.5 line-clamp-3 text-xs leading-relaxed text-slate-500">
                {{ product.description || "人工正规代充，下单付款并提交核验表单后按顺序极速处理。" }}
              </p>
            </div>

            <div class="mt-5 border-t border-slate-100 pt-4">
              <div class="flex items-center justify-between text-xs text-slate-500">
                <span class="inline-flex items-center gap-1">
                  <Clock class="h-3.5 w-3.5 text-slate-400" />
                  单笔约 {{ product.estimated_minutes }} 分钟
                </span>
                <div class="flex items-center gap-2">
                  <span class="rounded bg-amber-50 px-1.5 py-0.5 text-[11px] font-medium text-amber-700">
                    已售 {{ product.sold_count ?? 0 }}
                  </span>
                  <span :class="product.stock === 0 ? 'font-medium text-rose-600' : 'text-slate-500'">
                    {{ product.stock === -1 ? "库存充足" : product.stock === 0 ? "暂时售罄" : `剩余 ${product.stock} 件` }}
                  </span>
                </div>
              </div>

              <div class="mt-3 flex items-center justify-between">
                <div class="text-rose-600">
                  <span class="text-xs font-semibold">¥</span>
                  <span class="text-2xl font-extrabold">{{ product.price_yuan.toFixed(2) }}</span>
                </div>

                <button
                  type="button"
                  :disabled="product.stock === 0 || !product.can_order"
                  class="inline-flex items-center gap-1 rounded-xl px-4 py-2 text-sm font-semibold transition"
                  :class="
                    product.stock === 0 || !product.can_order
                      ? 'cursor-not-allowed bg-slate-100 text-slate-400'
                      : 'bg-indigo-600 text-white shadow-sm hover:bg-indigo-700'
                  "
                  @click="goCheckout(product.id)"
                >
                  <span>{{ product.stock === 0 ? "已售罄" : !product.can_order ? "额度不足" : "立即购买" }}</span>
                  <ChevronRight v-if="product.stock !== 0 && product.can_order" class="h-4 w-4" />
                </button>
              </div>
            </div>
          </article>
        </div>
      </section>

      <footer class="mt-12 flex flex-col items-center justify-between gap-2 border-t border-slate-200 pt-6 text-xs text-slate-400 sm:flex-row">
        <span>付款后请务必提交付款截图与转账单号以进入处理队列</span>
        <div class="flex flex-wrap items-center gap-4">
          <button type="button" class="hover:text-slate-600" @click="csModalOpen = true">添加微信客服</button>
          <router-link :to="trackPath" class="hover:text-slate-600">订单进度查询</router-link>
          <template v-if="!agentSlug">
            <router-link to="/agent/register" class="hover:text-indigo-600">申请成为代理</router-link>
            <router-link to="/agent/login" class="hover:text-indigo-600">代理工作台</router-link>
            <router-link to="/admin" class="hover:text-slate-600">总站管理后台</router-link>
          </template>
        </div>
      </footer>
    </main>

    <CustomerServiceModal
      :open="csModalOpen"
      :qr-url="overview?.cs_wechat_qr_url || ''"
      :wechat-id="overview?.cs_wechat_id || ''"
      @close="csModalOpen = false"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ChevronRight,
  Clock,
  MessageCircle,
  Search,
  ShieldCheck,
  Sparkles,
} from "lucide-vue-next";
import { apiClient, extractErrorMessage } from "../api/client";
import CustomerServiceModal from "../components/CustomerServiceModal.vue";
import { getRecentOrders } from "../utils/orderStorage";

const route = useRoute();
const router = useRouter();
const loading = ref(true);
const loadError = ref("");
const overview = ref(null);
const products = ref([]);
const selectedCategory = ref("全部");
const keyword = ref("");
const csModalOpen = ref(false);
const recentOrders = ref([]);
let refreshTimer = null;

// 若当前处于 /s/:slug 代理分站路由，则请求分站专属概况与定价接口
const agentSlug = computed(() => String(route.params.slug || "").trim().toLowerCase());
const trackPath = computed(() => (agentSlug.value ? `/s/${agentSlug.value}/track` : "/track"));

const categories = computed(() => {
  const set = new Set(products.value.map((p) => p.category).filter(Boolean));
  return ["全部", ...Array.from(set)];
});

const filteredProducts = computed(() => {
  const kw = keyword.value.trim().toLowerCase();
  return products.value.filter((p) => {
    const catMatch = selectedCategory.value === "全部" || p.category === selectedCategory.value;
    const kwMatch =
      !kw ||
      p.name.toLowerCase().includes(kw) ||
      p.description.toLowerCase().includes(kw) ||
      p.category.toLowerCase().includes(kw);
    return catMatch && kwMatch;
  });
});

function goCheckout(productId) {
  if (agentSlug.value) {
    router.push(`/s/${agentSlug.value}/checkout/${productId}`);
  } else {
    router.push(`/checkout/${productId}`);
  }
}

async function loadStoreData(silent = false) {
  if (!silent) loading.value = true;
  loadError.value = "";
  try {
    const overviewUrl = agentSlug.value ? `/s/${agentSlug.value}/overview` : "/shop/overview";
    const productsUrl = agentSlug.value ? `/s/${agentSlug.value}/products` : "/products";
    const [ovRes, prodRes] = await Promise.all([
      apiClient.get(overviewUrl),
      apiClient.get(productsUrl),
    ]);
    overview.value = ovRes.data;
    products.value = prodRes.data;
  } catch (err) {
    if (!silent) {
      loadError.value = extractErrorMessage(err, "加载商品信息失败，请确认服务已启动或分站地址有效");
    }
  } finally {
    loading.value = false;
  }
}

watch(agentSlug, () => {
  selectedCategory.value = "全部";
  loadStoreData();
});

onMounted(async () => {
  recentOrders.value = getRecentOrders();
  await loadStoreData();
  refreshTimer = setInterval(() => loadStoreData(true), 30000);
});

onUnmounted(() => {
  if (refreshTimer) clearInterval(refreshTimer);
});
</script>
