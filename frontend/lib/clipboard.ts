/** Chép chữ, trả về true nếu chép được. navigator.clipboard chỉ có trên HTTPS hoặc localhost; mở web qua IP Wi-Fi thì dùng execCommand. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const back = document.activeElement as HTMLElement | null;
    const area = document.createElement("textarea");
    area.value = text;
    area.readOnly = true; // không bật bàn phím điện thoại
    area.style.cssText = "position:fixed;top:0;opacity:0;font-size:16px";
    document.body.append(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    back?.focus({ preventScroll: true });
    return ok;
  }
}
