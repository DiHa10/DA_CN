"use client";

import { api, json } from "@/lib/api";
import { Icon3D } from "@/components/icon3d";
import { copyText } from "@/lib/clipboard";
import { ASPECT_LABEL, SENTIMENT_PILL } from "@/lib/labels";
import { shake } from "@/lib/motion";
import { Check, Copy, Phone, Star } from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

const RATING_WORD = ["", "Rất tệ", "Chưa tốt", "Bình thường", "Tốt", "Rất tốt"];

type QuickTag = { id: string; aspect: string; sentiment: "positive" | "negative"; label: string };
type PublicStore = { name: string; zalo_phone: string | null; quick_tags: QuickTag[] };

const formatPhone = (p: string) => p.replace(/^(\d{4})(\d{3})(\d+)$/, "$1 $2 $3");

/** Mã ngẫu nhiên của máy này: nhiều khách chung Wi-Fi có cùng IP, không có mã thì bị tính là một người gửi dồn dập. */
function deviceId(): string | null {
  try {
    const id = localStorage.getItem("device") ?? Math.random().toString(36).slice(2) + Date.now().toString(36);
    localStorage.setItem("device", id);
    return id;
  } catch {
    return null; // trình duyệt chặn lưu trữ: backend tính theo IP
  }
}

export default function PublicReviewPage() {
  const { slug } = useParams<{ slug: string }>();
  const [store, setStore] = useState<PublicStore | null>(null);
  const [loadError, setLoadError] = useState("");
  const [rating, setRating] = useState(0);
  const [hover, setHover] = useState(0); // rê chuột: xem trước số sao trước khi bấm
  const [tags, setTags] = useState<Record<string, string>>({}); // khía cạnh -> mã ô đang chọn
  const form = useRef<HTMLFormElement>(null);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [done, setDone] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api<PublicStore>(`/public/stores/${slug}`).then(setStore, (e) => setLoadError(e.message));
  }, [slug]);

  const catalog = store?.quick_tags ?? [];
  const chosen = Object.values(tags);
  const complaints = catalog.filter((t) => chosen.includes(t.id) && t.sentiment === "negative").length;
  // chê nặng: hiện số quản lý để khách gọi hoặc nhắn Zalo ngay
  const serious = (rating > 0 && rating <= 2) || complaints >= 2;
  const aspects = [...new Set(catalog.map((t) => t.aspect))];

  const toggle = (t: QuickTag) => setTags((cur) => {
    const next = { ...cur };
    if (next[t.aspect] === t.id) delete next[t.aspect];
    else next[t.aspect] = t.id;
    return next;
  });

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setSending(true);
    setError("");
    try {
      await api(`/public/stores/${slug}/reviews`, json("POST", {
        content: f.get("content") ?? "",
        author: f.get("author") || null,
        rating: rating || null,
        quick_tags: chosen,
        device: deviceId(),
      }));
      setDone(true);
    } catch (err) {
      setError((err as Error).message);
      shake(form.current);
    }
    setSending(false);
  }

  async function copyZalo() {
    if (!(await copyText(store!.zalo_phone!))) return;
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  return (
    <main className="min-h-screen bg-ground">
      <div className="mx-auto max-w-md px-5 py-10 sm:py-16">
        {loadError ? (
          <p role="alert">{loadError}. Bạn quét lại mã QR giúp quán nhé.</p>
        ) : !store ? (
          <p className="text-muted">Đang tải…</p>
        ) : done ? (
          <div>
            <Icon3D name="heart" size={112} className="pop mb-4" />
            <h1 style={{ animationDelay: "300ms" }} className="anim-rise text-[32px] leading-[1.15] font-bold tracking-[-0.02em] text-ink">Cảm ơn bạn đã góp ý</h1>
            <p style={{ animationDelay: "380ms" }} className="anim-rise mt-2 text-muted">{store.name} đã nhận được góp ý của bạn và sẽ đọc từng ý một.</p>
            {serious && store.zalo_phone && (
              <section aria-label="Nhắn Zalo cho quản lý" className="mt-8 rounded-lg border border-border bg-surface p-5">
                <h2 className="text-[17px] font-semibold text-ink">Muốn được xử lý ngay?</h2>
                <p className="mt-1 text-sm text-muted">Nhắn Zalo cho quản lý quán:</p>
                <div className="mt-3 flex flex-wrap items-center gap-3">
                  <span className="num text-[22px] font-semibold tracking-wide whitespace-nowrap text-ink">{formatPhone(store.zalo_phone)}</span>
                  <button type="button" onClick={copyZalo} className="btn h-11">
                    {copied ? <><Check aria-hidden className="size-4" />Đã chép</> : <><Copy aria-hidden strokeWidth={1.75} className="size-4" />Sao chép số</>}
                  </button>
                </div>
                <p className="mt-3 text-sm text-ink">Bạn mở Zalo, nhập số trên để nhắn góp ý cho quản lý ngay nhé.</p>
                <a href={`https://zalo.me/${store.zalo_phone}`} target="_blank" rel="noreferrer" className="btn btn-primary mt-4 h-12 w-full text-[16px]">Mở Zalo</a>
              </section>
            )}
          </div>
        ) : (
          <form ref={form} onSubmit={submit}>
            <p className="text-[15px] text-muted">Góp ý cho</p>
            <h1 className="mt-1 text-[32px] leading-[1.15] font-bold tracking-[-0.02em] text-ink sm:text-[40px]">{store.name}</h1>

            <fieldset className="mt-10">
              <legend className="label">Bạn thấy bữa ăn hôm nay thế nào?</legend>
              <div className="flex items-center gap-1" onMouseLeave={() => setHover(0)}>
                {[1, 2, 3, 4, 5].map((n) => (
                  <label key={n} onMouseEnter={() => setHover(n)} className="-ml-1.5 cursor-pointer rounded-md p-1.5 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent">
                    <input type="radio" name="rating" value={n} className="sr-only" checked={rating === n} onChange={() => setRating(n)} />
                    <Star aria-hidden strokeWidth={1.5}
                      className={`size-9 transition-colors duration-150 ${n <= (hover || rating) ? "fill-star text-star" : "text-control"} ${n === rating ? "pop" : ""}`} />
                    <span className="sr-only">{n} sao, {RATING_WORD[n]}</span>
                  </label>
                ))}
                <span aria-hidden className="ml-2 text-sm text-muted">{RATING_WORD[hover || rating]}</span>
              </div>
            </fieldset>

            {aspects.length > 0 && (
              <fieldset className="mt-8">
                <legend className="label">Chọn nhanh <span className="font-normal text-muted">(không bắt buộc)</span></legend>
                <div className="space-y-2">
                  {aspects.map((aspect) => (
                    <div key={aspect} role="group" aria-label={ASPECT_LABEL[aspect] ?? aspect} className="grid grid-cols-[84px_minmax(0,1fr)] items-center gap-2">
                      <span className="text-sm text-muted">{ASPECT_LABEL[aspect] ?? aspect}</span>
                      <div className="flex flex-wrap gap-2">
                        {catalog.filter((t) => t.aspect === aspect).map((t) => {
                          const on = tags[aspect] === t.id;
                          return (
                            <button key={t.id} type="button" aria-pressed={on} onClick={() => toggle(t)}
                              className={`inline-flex min-h-11 cursor-pointer items-center gap-1.5 rounded-full border px-3.5 text-[14px] transition-colors duration-150 ${on
                                ? `${SENTIMENT_PILL[t.sentiment]} ${t.sentiment === "negative" ? "border-[#b3362b]" : "border-[#2f70bb]"} font-medium`
                                : "border-control bg-white text-ink hover:bg-active"}`}>
                              {on && <Check aria-hidden strokeWidth={2.25} className="size-4" />}
                              {t.label}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}
                </div>
              </fieldset>
            )}

            <div className="mt-8">
              <label htmlFor="content" className="label">
                Điều bạn thích hoặc muốn quán sửa {chosen.length > 0 && <span className="font-normal text-muted">(không bắt buộc)</span>}
              </label>
              <textarea id="content" name="content" required={chosen.length === 0} minLength={chosen.length ? undefined : 2} maxLength={2000} rows={4}
                className="input h-auto py-2.5 text-[17px] leading-7" aria-describedby="content-hint" />
              <p id="content-hint" className="mt-1 text-xs text-muted">Món ăn, phục vụ, giá cả, không gian…</p>
            </div>

            {store.zalo_phone && (
              <section aria-label="Liên hệ quản lý" className="mt-6 rounded-lg border border-border bg-surface p-4">
                <p className="text-[15px] font-medium text-ink">Cần quán hỗ trợ ngay?</p>
                <p className="mt-1 text-sm text-muted">Gọi hoặc nhắn Zalo cho quản lý quán:</p>
                <p className="num mt-2 text-[22px] font-semibold tracking-wide text-ink">{formatPhone(store.zalo_phone)}</p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <a href={`tel:${store.zalo_phone}`} className="btn h-11"><Phone aria-hidden strokeWidth={1.75} className="size-4" />Gọi</a>
                  <a href={`https://zalo.me/${store.zalo_phone}`} target="_blank" rel="noreferrer" className="btn h-11">Nhắn Zalo</a>
                </div>
              </section>
            )}

            <div className="mt-5">
              <label htmlFor="author" className="label">Tên của bạn <span className="font-normal text-muted">(không bắt buộc)</span></label>
              <input id="author" name="author" maxLength={200} autoComplete="name" className="input text-base" />
            </div>

            {error && <p role="alert" className="mt-4 text-sm text-negative">{error}</p>}
            <button disabled={sending} className="btn btn-primary btn-go mt-8 h-12 w-full text-[16px]">{sending ? "Đang gửi…" : "Gửi góp ý"}</button>
          </form>
        )}
      </div>
    </main>
  );
}
