"use client";

import { HoldButton } from "@/components/hold-button";
import { MembersSettings } from "@/components/members-settings";
import { ReportSettings } from "@/components/report-settings";
import { useStores } from "@/components/store-context";
import { api, json, type Store } from "@/lib/api";
import { copyText } from "@/lib/clipboard";
import { ROLE_LABEL } from "@/lib/labels";
import { Check, Copy, ExternalLink, Plus } from "lucide-react";
import { QRCodeCanvas } from "qrcode.react";
import { useEffect, useState } from "react";

// "Phở Ngon Quận 1" -> "pho-ngon-quan-1"
const slugify = (s: string) =>
  s.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/gi, "d").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 100);

type Tab = "qr" | "report" | "members";
const TABS: [Tab, string][] = [["qr", "Mã QR"], ["report", "Báo cáo tuần"], ["members", "Thành viên"]];

// Danh sách quán bên trái, chi tiết của một quán bên phải: có bao nhiêu quán thì trang vẫn gọn trong một màn hình
export default function StoresPage() {
  const { stores, store, reload, select } = useStores();
  const [adding, setAdding] = useState(false);
  const [tab, setTab] = useState<Tab>("qr");
  const [error, setError] = useState("");
  const [origin, setOrigin] = useState("");
  useEffect(() => setOrigin(window.location.origin), []);

  async function remove(s: Store) {
    setError("");
    try {
      await api(`/stores/${s.id}`, { method: "DELETE" });
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const showForm = adding || stores?.length === 0;
  const owner = store?.role === "owner";
  const current = owner ? tab : "qr"; // báo cáo và thành viên chỉ chủ quán mới chỉnh được

  return (
    <div>
      <h1 className="title">Cửa hàng</h1>
      <p className="mt-1 mb-5 text-[15px] text-muted">{stores ? `${stores.length} cửa hàng, mỗi quán có một form góp ý riêng.` : "Đang tải…"}</p>

      <div className="grid items-start gap-5 lg:grid-cols-[272px_minmax(0,1fr)]">
        <nav aria-label="Danh sách cửa hàng" className="panel overflow-hidden lg:sticky lg:top-4">
          <ul className="divide-y divide-rule">
            {stores?.map((s) => {
              const active = !showForm && s.id === store?.id;
              return (
                <li key={s.id}>
                  <button type="button" aria-current={active ? "true" : undefined} onClick={() => { select(s.id); setAdding(false); setError(""); }}
                    className={`block min-h-14 w-full cursor-pointer px-4 py-2.5 text-left transition-colors duration-150 ${active ? "bg-active" : "hover:bg-active/60"}`}>
                    <span className="block truncate text-[14px] font-medium" title={s.name}>{s.name}</span>
                    <span className="block truncate text-xs text-muted">{ROLE_LABEL[s.role] ?? s.role}, /r/{s.slug}</span>
                  </button>
                </li>
              );
            })}
          </ul>
          <button type="button" onClick={() => setAdding(true)} aria-pressed={showForm}
            className={`flex min-h-11 w-full cursor-pointer items-center gap-2 border-t border-rule px-4 text-[14px] font-medium ${showForm ? "bg-active text-ink" : "text-muted hover:bg-active/60 hover:text-ink"}`}>
            <Plus aria-hidden strokeWidth={2} className="size-4" /> Thêm cửa hàng
          </button>
        </nav>

        {showForm ? (
          <section className="panel min-w-0 p-5">
            <h2 className="heading">Thêm cửa hàng</h2>
            <CreateForm origin={origin} onCreated={(s) => { select(s.id); setAdding(false); }} />
          </section>
        ) : store && (
          <section aria-label={store.name} className="panel min-w-0">
            <header className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 px-5 pt-4">
              <div className="min-w-0">
                <h2 className="heading truncate">{store.name}</h2>
                <p className="text-[13px] text-muted">Vai trò của bạn: {ROLE_LABEL[store.role] ?? store.role}</p>
              </div>
            </header>

            {owner && (
              <div role="group" aria-label="Mục cài đặt" className="mt-3 flex gap-5 border-b border-rule px-5">
                {TABS.map(([k, label]) => (
                  <button key={k} type="button" aria-pressed={current === k} onClick={() => setTab(k)}
                    className={`-mb-px h-11 cursor-pointer border-b-2 text-[14px] whitespace-nowrap md:h-10 ${current === k ? "border-ink font-medium text-ink" : "border-transparent text-muted hover:text-ink"}`}>
                    {label}
                  </button>
                ))}
              </div>
            )}

            <div className="p-5">
              {current === "qr" && <QrPanel key={store.id} store={store} origin={origin} />}
              {current === "report" && (
                <div className="max-w-xl">
                  <p className="mb-4 text-sm text-muted">Gửi 8:00 sáng thứ Hai: số đánh giá mới, tỉ lệ tiêu cực, khía cạnh bị chê tăng và vài góp ý tiêu biểu.</p>
                  <ReportSettings key={store.id} store={store} onSaved={reload} />
                </div>
              )}
              {current === "members" && (
                <div className="max-w-2xl">
                  <p className="mb-4 text-sm text-muted">
                    <b className="font-medium text-ink">Chủ quán</b> toàn quyền. <b className="font-medium text-ink">Quản lý</b> nhập đánh giá, xuất Excel, tạo gợi ý AI.{" "}
                    <b className="font-medium text-ink">Nhân viên</b> xem và trả lời đánh giá. Người được thêm phải có tài khoản trước.
                  </p>
                  <MembersSettings key={store.id} store={store} />
                </div>
              )}
            </div>

            {owner && (
              <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-rule px-5 py-3">
                <p className="text-[13px] text-muted">Xóa quán sẽ xóa toàn bộ đánh giá của quán, không thể hoàn tác.</p>
                <HoldButton onConfirm={() => remove(store)} confirmText={`Xóa cửa hàng "${store.name}" và toàn bộ đánh giá của nó? Không thể hoàn tác.`}>
                  Giữ để xóa cửa hàng
                </HoldButton>
                {error && <p role="alert" className="basis-full text-sm text-negative">{error}</p>}
              </footer>
            )}
          </section>
        )}
      </div>
    </div>
  );
}

function QrPanel({ store, origin }: { store: Store; origin: string }) {
  const [copied, setCopied] = useState(false);
  const url = `${origin}/r/${store.slug}`;
  const localOnly = /^https?:\/\/(localhost|127\.|\[::1\])/.test(origin);

  function download() {
    const canvas = document.getElementById(`qr-${store.id}`) as HTMLCanvasElement | null;
    if (!canvas) return;
    const a = document.createElement("a");
    a.href = canvas.toDataURL("image/png");
    a.download = `qr-${store.slug}.png`;
    a.click();
  }

  async function copy() {
    if (!(await copyText(url))) return;
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div className="flex flex-wrap items-start gap-6">
      <div className="size-[152px] flex-none rounded-md border border-border bg-white p-2">
        {origin && <QRCodeCanvas id={`qr-${store.id}`} value={url} size={1024} marginSize={4} style={{ width: 134, height: 134 }} role="img" aria-label={`Mã QR mở ${url}`} />}
      </div>
      <div className="min-w-0 flex-1 basis-64">
        <label htmlFor={`link-${store.id}`} className="label">Link form góp ý</label>
        <div className="flex gap-2">
          <input id={`link-${store.id}`} readOnly value={url} onFocus={(e) => e.target.select()} className="input min-w-0 flex-1 text-[14px] md:h-9" />
          <button type="button" onClick={copy} aria-label={copied ? "Đã chép link" : "Chép link"} title="Chép link"
            className="flex size-11 flex-none cursor-pointer items-center justify-center rounded-sm border border-control bg-surface text-ink hover:bg-active md:size-9">
            {copied ? <Check aria-hidden className="draw size-4" /> : <Copy aria-hidden strokeWidth={1.75} className="size-4" />}
          </button>
        </div>
        <p className="mt-2 text-sm text-muted">In mã QR đặt ở bàn hoặc quầy thu ngân. Khách quét, chấm sao và viết góp ý, hệ thống tự phân tích.</p>
        {localOnly && (
          <p role="alert" className="mt-2 text-sm text-negative">
            Bạn đang mở web bằng địa chỉ chỉ dùng được trên máy này, điện thoại của khách quét mã sẽ không vào được.
            Mở web bằng tên miền hoặc địa chỉ IP trong mạng Wi-Fi rồi hãy tải mã để in.
          </p>
        )}
        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" className="btn btn-primary" onClick={download}>Tải mã QR (PNG)</button>
          <a href={url} target="_blank" rel="noreferrer" className="btn">Mở form <ExternalLink aria-hidden strokeWidth={1.75} className="size-3.5" /></a>
        </div>
        {store.role === "owner" && <ZaloSetting key={store.id} store={store} />}
      </div>
    </div>
  );
}

// Số Zalo hiện trên trang cảm ơn khi khách chê nặng, để khách nhắn thẳng cho quản lý
function ZaloSetting({ store }: { store: Store }) {
  const { reload } = useStores();
  const [phone, setPhone] = useState(store.zalo_phone ?? "");
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setStatus(null);
    try {
      await api(`/stores/${store.id}/contact`, json("PUT", { zalo_phone: phone.trim() || null }));
      await reload();
      setStatus({ ok: true, text: phone.trim() ? "Đã lưu số quản lý." : "Đã bỏ số quản lý." });
    } catch (err) {
      setStatus({ ok: false, text: (err as Error).message });
    }
  }

  return (
    <form onSubmit={save} className="mt-6 border-t border-rule pt-5">
      <label htmlFor={`zalo-${store.id}`} className="label">Số điện thoại quản lý (gọi và Zalo)</label>
      <div className="flex gap-2">
        <input id={`zalo-${store.id}`} type="tel" inputMode="tel" maxLength={20} value={phone} onChange={(e) => setPhone(e.target.value)}
          placeholder="09xx xxx xxx" className="input min-w-0 flex-1 md:h-9" aria-describedby={`zalo-hint-${store.id}`} />
        <button className="btn">Lưu</button>
      </div>
      <p id={`zalo-hint-${store.id}`} className="mt-2 text-sm text-muted">
        Khi khách chê nặng, form góp ý hiện số này để khách gọi hoặc nhắn Zalo cho quản lý. Số này công khai với ai mở form góp ý, nên dùng số dành cho việc của quán.
      </p>
      {status && <p role={status.ok ? "status" : "alert"} className={`mt-1 text-sm ${status.ok ? "text-positive" : "text-negative"}`}>{status.text}</p>}
    </form>
  );
}

function CreateForm({ origin, onCreated }: { origin: string; onCreated: (s: Store) => void }) {
  const { reload } = useStores();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [error, setError] = useState("");

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const store = await api<Store>("/stores", json("POST", { name, slug }));
      await reload();
      onCreated(store);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form onSubmit={create} className="mt-4 max-w-xl space-y-4">
      <div>
        <label htmlFor="name" className="label">Tên cửa hàng</label>
        <input id="name" required maxLength={200} className="input" value={name}
          onChange={(e) => { setName(e.target.value); if (!slugTouched) setSlug(slugify(e.target.value)); }} />
      </div>
      <div>
        <label htmlFor="slug" className="label">Đường dẫn</label>
        <input id="slug" required pattern="[a-z0-9\-]{3,100}" className="input" value={slug} aria-describedby="slug-hint"
          onChange={(e) => { setSlug(e.target.value); setSlugTouched(true); }} />
        <p id="slug-hint" className="mt-1 text-xs break-all text-muted">Chữ thường không dấu, số và dấu gạch ngang: {origin}/r/{slug || "…"}</p>
      </div>
      {error && <p role="alert" className="text-sm text-negative">{error}</p>}
      <button className="btn btn-primary">Tạo cửa hàng</button>
    </form>
  );
}
