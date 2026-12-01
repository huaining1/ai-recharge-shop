<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm"
    @click.self="$emit('close')"
  >
    <div class="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl">
      <div class="flex items-center justify-between border-b border-slate-100 pb-3">
        <div class="flex items-center gap-2">
          <MessageCircle class="h-5 w-5 text-emerald-600" />
          <h3 class="text-base font-semibold text-slate-900">添加客服微信</h3>
        </div>
        <button
          type="button"
          class="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          @click="$emit('close')"
        >
          <X class="h-5 w-5" />
        </button>
      </div>

      <div class="mt-4 flex flex-col items-center text-center">
        <div
          v-if="qrUrl"
          class="overflow-hidden rounded-xl border border-slate-200 bg-white p-2 shadow-sm"
        >
          <img :src="qrUrl" alt="客服微信二维码" class="h-52 w-52 object-contain" />
        </div>
        <div
          v-else
          class="flex h-44 w-44 flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-4 text-xs text-slate-500"
        >
          <QrCode class="mb-2 h-8 w-8 text-slate-400" />
          <span>店主暂未上传微信二维码，请在后台「店铺设置」中上传</span>
        </div>

        <p class="mt-3 text-xs text-slate-500">
          微信扫一扫或长按识别二维码，添加客服沟通催单/售后
        </p>

        <div
          v-if="wechatId"
          class="mt-3 flex w-full items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-sm"
        >
          <span class="text-slate-600">微信号：<strong class="text-slate-900">{{ wechatId }}</strong></span>
          <button
            type="button"
            class="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
            @click="handleCopy(wechatId, '微信号')"
          >
            <Copy class="h-3.5 w-3.5" />
            复制
          </button>
        </div>

        <div
          v-if="orderNo"
          class="mt-2 flex w-full items-center justify-between rounded-xl bg-indigo-50 px-3 py-2 text-xs text-indigo-800"
        >
          <span class="truncate">订单号：{{ orderNo }}</span>
          <button
            type="button"
            class="ml-2 shrink-0 rounded-md bg-indigo-600 px-2 py-1 text-white hover:bg-indigo-700"
            @click="handleCopy(orderNo, '订单号')"
          >
            复制单号
          </button>
        </div>

        <p v-if="copiedTip" class="mt-2 text-xs font-medium text-emerald-600">{{ copiedTip }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { Copy, MessageCircle, QrCode, X } from "lucide-vue-next";
import { copyText } from "../utils/orderStorage";

defineProps({
  open: { type: Boolean, default: false },
  qrUrl: { type: String, default: "" },
  wechatId: { type: String, default: "" },
  orderNo: { type: String, default: "" },
});

defineEmits(["close"]);

const copiedTip = ref("");

async function handleCopy(text, label) {
  const ok = await copyText(text);
  copiedTip.value = ok ? `${label}已复制` : "复制失败，请手动复制";
  setTimeout(() => {
    copiedTip.value = "";
  }, 2000);
}
</script>
