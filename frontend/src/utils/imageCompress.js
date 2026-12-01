/**
 * Compress payment screenshots in-browser via Canvas before uploading.
 */
export async function compressImageFile(file, maxDimension = 1280, quality = 0.82) {
  if (!file || !file.type.startsWith("image/")) {
    throw new Error("请选择有效的图片文件（JPG / PNG / WEBP）");
  }

  // Small files (< 350 KB) can upload directly without re-encoding
  if (file.size <= 350 * 1024) {
    return file;
  }

  const imageBitmap = await createImageBitmap(file);
  try {
    let { width, height } = imageBitmap;
    if (Math.max(width, height) > maxDimension) {
      const ratio = maxDimension / Math.max(width, height);
      width = Math.round(width * ratio);
      height = Math.round(height * ratio);
    }

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(imageBitmap, 0, 0, width, height);

    const blob = await new Promise((resolve) =>
      canvas.toBlob(resolve, "image/jpeg", quality)
    );
    if (!blob || blob.size >= file.size) {
      return file;
    }

    const cleanName = file.name.replace(/\.[^.]+$/, "") + ".jpg";
    return new File([blob], cleanName, { type: "image/jpeg" });
  } finally {
    imageBitmap.close();
  }
}

export function formatFileSize(bytes) {
  if (!bytes) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
