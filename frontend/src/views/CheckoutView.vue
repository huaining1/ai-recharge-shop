<template>
  <div class="min-h-screen bg-slate-50 pb-16">
    <header class="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div class="mx-auto flex max-w-3xl items-center justify-between px-4 py-3">
        <router-link :to="homePath" class="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900">
          <ArrowLeft class="h-4 w-4" />
          <span>返回商品列表</span>
        </router-link>
        <span class="text-sm font-semibold text-slate-900">下单付款与表单提交</span>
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

    <main class="mx-auto max-w-3xl px-4 pt-5">
      <div v-if="loading" class="h-64 animate-pulse rounded-2xl bg-white p-6 shadow-sm" />

      <div v-else-if="!product" class="rounded-2xl bg-white p-10 text-center shadow-sm">
        <p class="text-sm text-slate-500">该商品不存在或已下架</p>
        <router-link :to="homePath" class="mt-4 inline-block rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white">
          返回首页挑选其他产品
        </router-link>
      </div>

      <form v-else class="space-y-5" @submit.prevent="submitOrder">
        <!-- Shop Resting Alert -->
        <div
          v-if="overview && !overview.is_open"
          class="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800"
        >
          <strong>提示：店主当前处于休息状态</strong>（营业时间：{{ overview.business_hours_text }}）。您仍可正常付款提交进入队列，店主恢复营业后将按顺序第一时间处理。
        </div>

        <!-- Out of Stock Alert -->
        <div
          v-if="product.stock === 0"
          class="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-700"
        >
          该商品当前已售罄，暂不支持下单提交，请联系客服或返回首页选购其他产品。
        </div>

        <!-- 代理分站额度不足拦截提示 -->
        <div
          v-else-if="agentSlug && product.can_order === false"
          class="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs font-medium text-amber-800"
        >
          当前分站可用发货额度不足，请先点击右上角「联系客服」确认后再下单。
        </div>

        <!-- Product Summary -->
        <section class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div class="flex flex-wrap items-center gap-2">
                <span class="rounded-md bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-600">
                  {{ product.category }}
                </span>
                <span class="rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                  已售 {{ product.sold_count ?? 0 }} 件
                </span>
                <span
                  v-if="overview"
                  class="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600"
                >
                  当前前方 {{ overview.active_queue_count }} 单排队 · 预计约 {{ overview.new_order_eta_min }} ~ {{ overview.new_order_eta_max }} 分钟
                </span>
              </div>
              <h1 class="mt-1.5 text-lg font-bold text-slate-900">{{ product.name }}</h1>
              <p class="mt-1 text-xs text-slate-500">{{ product.description }}</p>
            </div>

            <div class="flex items-center justify-between gap-4 border-t border-slate-100 pt-3 sm:flex-col sm:items-end sm:border-t-0 sm:pt-0">
              <div class="flex items-center gap-2">
                <span class="text-xs text-slate-500">数量</span>
                <div class="inline-flex items-center rounded-xl border border-slate-200">
                  <button
                    type="button"
                    class="px-2.5 py-1 text-slate-600 hover:bg-slate-50"
                    @click="decreaseQty"
                  >
                    -
                  </button>
                  <span class="min-w-[2rem] text-center text-sm font-semibold">{{ quantity }}</span>
                  <button
                    type="button"
                    class="px-2.5 py-1 text-slate-600 hover:bg-slate-50"
                    @click="increaseQty"
                  >
                    +
                  </button>
                </div>
              </div>
              <div class="text-right">
                <div class="text-xs text-slate-400">应付总金额</div>
                <div class="text-2xl font-extrabold text-rose-600">¥{{ totalPriceYuan }}</div>
              </div>
            </div>
          </div>
        </section>

        <!-- Step 1: Payment QR Code -->
        <section class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <div class="flex items-center gap-2">
            <span class="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white">1</span>
            <h2 class="text-base font-bold text-slate-900">选择收款码并转账付款</h2>
          </div>

          <div class="mt-4 grid grid-cols-2 gap-3">
            <button
              type="button"
              class="flex items-center justify-center gap-2 rounded-xl border-2 px-4 py-3 text-sm font-semibold transition"
              :class="
                paymentMethod === 'alipay'
                  ? 'border-blue-500 bg-blue-50/60 text-blue-700'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
              "
              @click="paymentMethod = 'alipay'"
            >
              <span class="inline-block h-2.5 w-2.5 rounded-full bg-blue-500" />
              支付宝收款码
            </button>

            <button
              type="button"
              class="flex items-center justify-center gap-2 rounded-xl border-2 px-4 py-3 text-sm font-semibold transition"
              :class="
                paymentMethod === 'wechat'
                  ? 'border-emerald-500 bg-emerald-50/60 text-emerald-700'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
              "
              @click="paymentMethod = 'wechat'"
            >
              <span class="inline-block h-2.5 w-2.5 rounded-full bg-emerald-500" />
              微信收款码
            </button>
          </div>

          <div class="mt-4 flex flex-col items-center rounded-2xl bg-slate-50 p-5 text-center">
            <div class="mb-2 text-xs text-slate-500">
              请使用{{ paymentMethod === "alipay" ? "支付宝" : "微信" }}扫码支付
              <strong class="mx-1 text-base text-rose-600">¥{{ totalPriceYuan }}</strong>
            </div>

            <div
              v-if="activeQrUrl"
              class="overflow-hidden rounded-xl border border-slate-200 bg-white p-2 shadow-sm"
            >
              <img :src="activeQrUrl" alt="收款码" class="h-56 w-56 object-contain" />
            </div>
            <div
              v-else
              class="flex h-48 w-56 flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-white px-4 text-xs text-slate-500"
            >
              <QrCode class="mb-2 h-9 w-9 text-slate-400" />
              <span>店主尚未上传{{ paymentMethod === "alipay" ? "支付宝" : "微信" }}收款码</span>
              <span class="mt-1 text-[11px] text-slate-400">可先联系客服或在后台设置中上传</span>
            </div>

            <p class="mt-3 text-xs text-slate-500">
              手机端可长按或截图后用{{ paymentMethod === "alipay" ? "支付宝" : "微信" }}扫一扫，付完款后请保留<strong>付款截图</strong>和<strong>转账单号</strong>。
            </p>
          </div>
        </section>

        <!-- Step 2: Verification & Recharge Form -->
        <section class="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span class="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white">2</span>
              <h2 class="text-base font-bold text-slate-900">填写核验凭证与充值账号</h2>
            </div>
            <span class="inline-flex items-center gap-1 text-[11px] text-slate-400">
              <Lock class="h-3.5 w-3.5" />
              敏感信息隐私保护
            </span>
          </div>

          <div class="mt-4 space-y-4">
            <!-- Screenshot Upload (Click / Drag-Drop / Ctrl+V Paste) -->
            <div>
              <div class="mb-1.5 flex items-center justify-between">
                <label class="text-sm font-medium text-slate-700">
                  付款截图 <span class="text-rose-500">*</span>
                </label>
                <span class="text-[11px] text-slate-400">支持点击、拖拽图片或直接 Ctrl+V 粘贴截图</span>
              </div>

              <label
                class="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-4 transition"
                :class="
                  isDragging
                    ? 'border-indigo-500 bg-indigo-50/70'
                    : 'border-slate-300 bg-slate-50/70 hover:border-indigo-400 hover:bg-indigo-50/30'
                "
                @dragover.prevent="isDragging = true"
                @dragleave.prevent="isDragging = false"
                @drop.prevent="handleDropScreenshot"
              >
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  class="hidden"
                  @change="handleScreenshotChange"
                />
                <template v-if="previewUrl">
                  <img :src="previewUrl" alt="付款截图预览" class="max-h-52 rounded-lg object-contain shadow-sm" />
                  <span class="mt-2 text-xs text-indigo-600">
                    点击或拖拽更换截图（{{ compressionNote }}）
                  </span>
                </template>
                <template v-else>
                  <UploadCloud class="h-8 w-8 text-indigo-500" />
                  <span class="mt-1.5 text-sm font-medium text-slate-700">点击上传 / 拖拽 / Ctrl+V 粘贴付款成功截图</span>
                  <span class="mt-0.5 text-xs text-slate-400">支持 JPG / PNG / WEBP，自动压缩上传</span>
                </template>
              </label>
            </div>

            <!-- Trade No -->
            <div>
              <label class="mb-1.5 block text-sm font-medium text-slate-700">
                转账单号 / 交易流水号 <span class="text-rose-500">*</span>
              </label>
              <input
                v-model="tradeNo"
                type="text"
                required
                placeholder="在付款账单详情中复制交易单号（防重复核对用）"
                class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </div>

            <!-- Dynamic Product Form Fields -->
            <div v-for="field in product.form_fields" :key="field.key">
              <div class="mb-1.5 flex items-center justify-between">
                <label class="text-sm font-medium text-slate-700">
                  {{ field.label }}
                  <span v-if="field.required" class="text-rose-500">*</span>
                </label>
                <span
                  v-if="field.sensitive"
                  class="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700"
                >
                  🔒 隐私字段（完成后可清理）
                </span>
              </div>

              <textarea
                v-if="field.type === 'textarea'"
                v-model="formValues[field.key]"
                rows="3"
                :required="field.required"
                :placeholder="field.placeholder"
                class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
              <div v-else-if="field.type === 'password'" class="relative">
                <input
                  v-model="formValues[field.key]"
                  :type="showPasswords[field.key] ? 'text' : 'password'"
                  :required="field.required"
                  :placeholder="field.placeholder"
                  class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 pr-10 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
                <button
                  type="button"
                  class="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  @click="showPasswords[field.key] = !showPasswords[field.key]"
                >
                  <EyeOff v-if="showPasswords[field.key]" class="h-4 w-4" />
                  <Eye v-else class="h-4 w-4" />
                </button>
              </div>
              <input
                v-else
                v-model="formValues[field.key]"
                type="text"
                :required="field.required"
                :placeholder="field.placeholder"
                class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </div>

            <!-- Fallback generic account field if product has 0 custom fields -->
            <div v-if="!product.form_fields || product.form_fields.length === 0">
              <label class="mb-1.5 block text-sm font-medium text-slate-700">
                充值账号 / 备注说明 <span class="text-rose-500">*</span>
              </label>
              <input
                v-model="formValues.account"
                type="text"
                required
                placeholder="请输入需要充值的 AI 账号或邮箱"
                class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </div>

            <!-- Contact Info & Customer Remark -->
            <div class="grid gap-4 sm:grid-cols-2">
              <div>
                <label class="mb-1.5 block text-sm font-medium text-slate-700">
                  您的微信号 / 邮箱（方便通知）
                </label>
                <input
                  v-model="contactInfo"
                  type="text"
                  placeholder="选填：如微信号或邮箱"
                  class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
              </div>
              <div>
                <label class="mb-1.5 block text-sm font-medium text-slate-700">给店主留言（选填）</label>
                <input
                  v-model="customerRemark"
                  type="text"
                  placeholder="如有特殊要求或二步验证说明请填写"
                  class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
              </div>
            </div>
          </div>

          <div
            v-if="errorMsg"
            class="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700"
          >
            {{ errorMsg }}
          </div>

          <div class="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <button
              type="button"
              class="inline-flex items-center justify-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-700 hover:bg-emerald-100"
              @click="csModalOpen = true"
            >
              <MessageCircle class="h-4 w-4" />
              <span>加客服微信二维码</span>
            </button>

            <button
              type="submit"
              :disabled="submitting || product.stock === 0 || (agentSlug && product.can_order === false)"
              class="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-md transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60 sm:flex-initial sm:min-w-[220px]"
            >
              <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
              <span>{{
                product.stock === 0
                  ? "商品暂时售罄"
                  : agentSlug && product.can_order === false
                    ? "分站额度不足，暂停接单"
                    : submitting
                      ? "正在提交并分配排队..."
                      : "我已付款，提交并查看排队"
              }}</span>
            </button>
          </div>
        </section>
      </form>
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
import { computed, onMounted, onUnmounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import {
  ArrowLeft,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  MessageCircle,
  QrCode,
  UploadCloud,
} from "lucide-vue-next";
import { apiClient, extractErrorMessage } from "../api/client";
import CustomerServiceModal from "../components/CustomerServiceModal.vue";
import { compressImageFile, formatFileSize } from "../utils/imageCompress";
import { saveRecentOrder } from "../utils/orderStorage";

const route = useRoute();
const router = useRouter();

// 支持直营前台与 /s/:slug 代理分站结账
const agentSlug = computed(() => String(route.params.slug || "").trim().toLowerCase());
const homePath = computed(() => (agentSlug.value ? `/s/${agentSlug.value}` : "/"));
const trackPath = computed(() => (agentSlug.value ? `/s/${agentSlug.value}/track` : "/track"));

const loading = ref(true);
const overview = ref(null);
const product = ref(null);
const quantity = ref(1);
const paymentMethod = ref("alipay");
const tradeNo = ref("");
const contactInfo = ref("");
const customerRemark = ref("");
const formValues = reactive({});
const showPasswords = reactive({});

const screenshotFile = ref(null);
const previewUrl = ref("");
const compressionNote = ref("");
const isDragging = ref(false);
const submitting = ref(false);
const errorMsg = ref("");
const csModalOpen = ref(false);

const totalPriceYuan = computed(() => {
  if (!product.value) return "0.00";
  return ((product.value.price_cents * quantity.value) / 100).toFixed(2);
});

const activeQrUrl = computed(() => {
  if (!overview.value) return "";
  return paymentMethod.value === "alipay"
    ? overview.value.alipay_qr_url
    : overview.value.wechat_pay_qr_url;
});

function decreaseQty() {
  if (quantity.value > 1) quantity.value -= 1;
}

function increaseQty() {
  const maxQty = product.value?.stock > 0 ? Math.min(99, product.value.stock) : 99;
  if (quantity.value < maxQty) quantity.value += 1;
}

async function processScreenshotFile(rawFile) {
  if (!rawFile) return;
  errorMsg.value = "";
  try {
    const compressed = await compressImageFile(rawFile);
    screenshotFile.value = compressed;
    if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
    previewUrl.value = URL.createObjectURL(compressed);
    if (compressed.size < rawFile.size) {
      compressionNote.value = `已压缩 ${formatFileSize(rawFile.size)} → ${formatFileSize(compressed.size)}`;
    } else {
      compressionNote.value = formatFileSize(compressed.size);
    }
  } catch (err) {
    errorMsg.value = err.message || "图片处理失败";
  }
}

async function handleScreenshotChange(event) {
  const rawFile = event.target.files?.[0];
  await processScreenshotFile(rawFile);
  event.target.value = "";
}

async function handleDropScreenshot(event) {
  isDragging.value = false;
  const rawFile = event.dataTransfer?.files?.[0];
  await processScreenshotFile(rawFile);
}

async function handlePasteScreenshot(event) {
  const items = event.clipboardData?.items;
  if (!items) return;
  for (const item of items) {
    if (item.type.startsWith("image/")) {
      const file = item.getAsFile();
      if (file) {
        await processScreenshotFile(file);
        break;
      }
    }
  }
}

async function submitOrder() {
  errorMsg.value = "";
  if (!screenshotFile.value) {
    errorMsg.value = "请先上传付款成功截图";
    return;
  }
  if (!tradeNo.value.trim()) {
    errorMsg.value = "请填写转账单号";
    return;
  }

  submitting.value = true;
  try {
    const formData = new FormData();
    formData.append("product_id", String(product.value.id));
    formData.append("quantity", String(quantity.value));
    formData.append("payment_method", paymentMethod.value);
    formData.append("trade_no", tradeNo.value.trim());
    formData.append("form_data_json", JSON.stringify({ ...formValues }));
    formData.append("contact_info", contactInfo.value.trim());
    formData.append("customer_remark", customerRemark.value.trim());
    if (agentSlug.value) {
      formData.append("agent_slug", agentSlug.value);
    }
    formData.append("screenshot", screenshotFile.value);

    const { data } = await apiClient.post("/orders", formData, {
      headers: { "Content-Type": "multipart/form-data" },
    });

    saveRecentOrder({
      order_no: data.order_no,
      query_token: data.query_token,
      product_name: data.product_name,
      total_price_yuan: data.total_price_yuan,
      created_at: data.created_at,
    });

    router.push({
      path: trackPath.value,
      query: { order_no: data.order_no, token: data.query_token },
    });
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, "提交失败，请检查表单内容");
  } finally {
    submitting.value = false;
  }
}

onMounted(async () => {
  window.addEventListener("paste", handlePasteScreenshot);
  try {
    const overviewUrl = agentSlug.value ? `/s/${agentSlug.value}/overview` : "/shop/overview";
    const productsUrl = agentSlug.value ? `/s/${agentSlug.value}/products` : "/products";
    const [ovRes, prodRes] = await Promise.all([
      apiClient.get(overviewUrl),
      apiClient.get(productsUrl),
    ]);
    overview.value = ovRes.data;
    const id = Number(route.params.id);
    product.value = prodRes.data.find((p) => p.id === id) || null;
    if (product.value?.form_fields) {
      for (const f of product.value.form_fields) {
        formValues[f.key] = "";
      }
    }
    if (!overview.value.alipay_qr_url && overview.value.wechat_pay_qr_url) {
      paymentMethod.value = "wechat";
    }
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, "加载商品信息失败，请刷新重试");
  } finally {
    loading.value = false;
  }
});

onUnmounted(() => {
  window.removeEventListener("paste", handlePasteScreenshot);
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
});
</script>
