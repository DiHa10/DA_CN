"use client";

import { useNegativeAlert } from "@/components/negative-alert";
import { Icon3D } from "@/components/icon3d";
import { ReplyBox } from "@/components/reply-box";
import { AspectChip, SentimentBadge } from "@/components/sentiment-badge";
import { AspectEditor } from "@/components/aspect-editor";
import { HandlingBox } from "@/components/handling-box";
import { Skeleton } from "@/components/skeleton";
import { useStores } from "@/components/store-context";
import { api, can, json, type Review } from "@/lib/api";
import { ASPECT_LABEL, formatDate, SENTIMENT_LABEL, SOURCE_LABEL, SPAM_LABEL } from "@/lib/labels";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";

const PAGE = 50;
const REFRESH_MS = 5000;
const TABS = [["", "Tất cả"], ["negative", SENTIMENT_LABEL.negative], ["neutral", SENTIMENT_LABEL.neutral], ["positive", SENTIMENT_LABEL.positive]];
const FILTERS = ["q", "complaint", "status", "aspect", "source", "replied", "spam", "hidden", "date_from", "date_to"] as const;

export default function ReviewsPage() {
  return (
    <Suspense fallback={<p className="text-muted">Đang tải…</p>}>
      <Reviews />
    </Suspense>
  );
}

function Reviews() {
  const { store } = useStores();
  const params = useSearchParams();
  const pathname = usePathname();
  const [reviews, setReviews] = useState<Review[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState("");
  const { newIds, markSeen } = useNegativeAlert();
  const [shownNew, setShownNew] = useState<Set<number>>(new Set());
  const query = params.toString();
  const sentiment = params.get("sentiment") ?? "";

  const list = useRef(0); // mỗi lần đổi quán hoặc bộ lọc là một danh sách mới: bỏ kết quả của danh sách cũ về muộn

  async function fetchPage(before?: number) {
    const req = before ? list.current : ++list.current;
    const q = new URLSearchParams(query);
    q.set("limit", String(PAGE));
    if (before) q.set("before", String(before));
    try {
      const page = await api<Review[]>(`/stores/${store!.id}/reviews?${q}`);
      if (req !== list.current) return;
      setHasMore(page.length === PAGE);
      // bấm đúp "Tải thêm": lần sau thấy dòng cuối đã khác thì bỏ, không thêm trùng
      setReviews((cur) => (!before || !cur ? page : cur[cur.length - 1].id === before ? [...cur, ...page] : cur));
    } catch (e) {
      if (req === list.current) setError((e as Error).message);
    }
  }

  useEffect(() => {
    if (!store) return;
    setReviews(null);
    setError("");
    fetchPage();
    // theo id: danh sách quán tải lại tạo object mới, không được xóa danh sách đang xem
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store?.id, query]);

  // vừa nhập xong thì vài giây tới vài phút sau mới có kết quả: tự cập nhật các dòng "Đang phân tích…", khỏi phải tải lại trang
  const waiting = reviews?.some((r) => !r.analysis) ?? false;
  const shown = Math.min(200, reviews?.length ?? 0); // 200: mức tối đa backend cho một lần tải
  useEffect(() => {
    if (!store || !waiting) return;
    const req = list.current;
    let left = 120; // quá 10 phút mà chưa xong thì thôi hỏi (model lỗi, chờ backend chạy lại)
    const t = setInterval(async () => {
      if (--left <= 0) clearInterval(t);
      const q = new URLSearchParams(query);
      q.set("limit", String(shown));
      const fresh = await api<Review[]>(`/stores/${store.id}/reviews?${q}`).catch(() => null);
      if (!fresh || req !== list.current) return;
      const byId = new Map(fresh.map((r) => [r.id, r]));
      setReviews((cur) => cur && cur.map((r) => (r.analysis ? r : byId.get(r.id) ?? r)));
    }, REFRESH_MS);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [store?.id, query, waiting, shown]);

  function setFilter(key: string, value: string) {
    const q = new URLSearchParams(location.search); // không dùng query: đổi hai bộ lọc liên tiếp thì query chưa kịp có cái trước
    if (value) q.set(key, value);
    else q.delete(key);
    history.replaceState(null, "", `${pathname}?${q}`); // đổi địa chỉ ngay, router.replace phải chờ máy chủ
  }

  // mở danh sách tiêu cực = đã xem; giữ nhãn "Mới" trên các dòng vừa xem cho tới khi rời trang
  useEffect(() => {
    if (sentiment !== "negative" || !reviews || newIds.size === 0) return;
    setShownNew(new Set(newIds));
    markSeen();
  }, [sentiment, reviews, newIds, markSeen]);

  const replace = (saved: Review) => setReviews((cur) => cur && cur.map((x) => (x.id === saved.id ? saved : x)));

  async function toggleHidden(r: Review) {
    try {
      replace(await api<Review>(`/stores/${store!.id}/reviews/${r.id}/hidden`, json("PUT", { hidden: !r.hidden })));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const select = (key: string, label: string, options: Record<string, string>) => (
    <>
      <label htmlFor={key} className="sr-only">{label}</label>
      <select id={key} className="control" value={params.get(key) ?? ""} onChange={(e) => setFilter(key, e.target.value)}>
        <option value="">{label}: tất cả</option>
        {Object.entries(options).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </>
  );

  return (
    <div>
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="title">Đánh giá</h1>
          <p className="mt-1 text-[15px] text-muted">Mọi đánh giá của {store?.name}, mới nhất trước.</p>
        </div>
        <div className="flex gap-2">
          {store && can(store, "manager") && (
            <a className="btn" href={`/api/backend/stores/${store.id}/reviews/export.xlsx${query ? `?${query}` : ""}`}>
              Xuất Excel
            </a>
          )}
          {can(store, "manager") && <Link href="/import" className="btn btn-primary btn-go">Nhập đánh giá</Link>}
        </div>
      </header>

      <Tabs value={sentiment} onChange={(v) => setFilter("sentiment", v)} />

      <div className="mt-5 flex flex-wrap items-center gap-2">
        {/* tìm khi bấm Enter (không tìm theo từng phím: mỗi lần là một truy vấn); key để ô trống lại khi xóa bộ lọc */}
        <form role="search" key={params.get("q") ?? ""} onSubmit={(e) => {
          e.preventDefault();
          setFilter("q", String(new FormData(e.currentTarget).get("q") ?? "").trim());
        }}>
          <label htmlFor="q" className="sr-only">Tìm trong nội dung đánh giá</label>
          <input id="q" name="q" type="search" maxLength={100} defaultValue={params.get("q") ?? ""}
            placeholder="Tìm chữ, bấm Enter" className="control w-48" />
        </form>
        {select("aspect", "Khía cạnh", ASPECT_LABEL)}
        {select("source", "Nguồn", SOURCE_LABEL)}
        {select("replied", "Phản hồi", { false: "Chưa trả lời", true: "Đã trả lời" })}
        {select("status", "Xử lý", { open: "Chưa xong", todo: "Chưa xử lý", doing: "Đang xử lý", done: "Đã xử lý" })}
        {select("spam", "Spam", { true: "Nghi spam", false: "Không nghi spam" })}
        {select("hidden", "Thống kê", { false: "Đang tính", true: "Đã ẩn" })}
        {/* khoảng ngày xuống hàng cùng nhau, chữ "Từ" không bị bỏ lại cuối hàng trên */}
        <span className="flex w-full items-center gap-2 sm:w-auto">
          <label htmlFor="date_from" className="text-sm text-muted">Từ</label>
          <input id="date_from" type="date" className="control min-w-0 flex-1 sm:flex-none" value={params.get("date_from") ?? ""} onChange={(e) => setFilter("date_from", e.target.value)} />
          <label htmlFor="date_to" className="text-sm text-muted">đến</label>
          <input id="date_to" type="date" className="control min-w-0 flex-1 sm:flex-none" value={params.get("date_to") ?? ""} onChange={(e) => setFilter("date_to", e.target.value)} />
        </span>
        {FILTERS.some((f) => params.get(f)) && (
          <button className="cursor-pointer px-2 text-sm font-medium text-accent hover:underline"
            onClick={() => history.replaceState(null, "", sentiment ? `${pathname}?sentiment=${sentiment}` : pathname)}>
            Xóa bộ lọc
          </button>
        )}
        {reviews && (
          <p className="num ml-auto text-sm text-muted">{reviews.length}{hasMore && "+"} đánh giá</p>
        )}
      </div>

      {error && <p role="alert" className="mt-4 text-sm">Không tải được đánh giá: {error}</p>}
      {!reviews && !error && <Skeleton lines={6} className="mt-6" />}
      {reviews?.length === 0 && (
        <div className="mt-4 flex items-center gap-4 rounded-lg border border-dashed border-control px-4 py-4 text-sm text-muted">
          <Icon3D name="zoom" size={56} />
          Không có đánh giá nào khớp bộ lọc.
        </div>
      )}

      {reviews && reviews.length > 0 && (
        <table className="mt-4 w-full text-left">
          <thead className="hidden text-xs text-muted md:table-header-group">
            <tr>
              <th className="py-2 pr-4 font-normal">Nội dung</th>
              <th className="w-32 py-2 pr-4 font-normal">Nguồn</th>
              <th className="w-16 py-2 pr-4 text-right font-normal">Sao</th>
              <th className="w-28 py-2 pr-4 text-right font-normal">Ngày</th>
              {!sentiment && <th className="w-24 py-2 font-normal">Cảm xúc</th>}
            </tr>
          </thead>
          <tbody>
            {reviews.map((r) => (
              <tr key={r.id} className="flex flex-wrap items-center gap-x-3 border-t border-rule py-3 md:table-row md:[&>td]:align-top">
                <td className="w-full md:w-auto md:py-3 md:pr-4">
                  <p>
                    {shownNew.has(r.id) && <span className="sign mr-2">Mới</span>}
                    <span className={`hand strike ${r.hidden ? "on text-muted" : ""}`}>{r.content}</span>
                  </p>
                  {r.quick_tag_labels.length > 0 && (
                    <p className="mt-1 flex flex-wrap gap-1.5" aria-label="Khách chọn nhanh">
                      {r.quick_tag_labels.map((t) => <span key={t} className="rounded-full border border-border px-2 py-px text-xs text-ink">{t}</span>)}
                    </p>
                  )}
                  {(r.spam_reasons || r.hidden) && (
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                      {r.spam_reasons && (
                        <span className="rounded border border-control px-1.5 py-0.5 text-ink">
                          Nghi spam: {r.spam_reasons.map((x) => SPAM_LABEL[x] ?? x).join(", ")}
                        </span>
                      )}
                      {r.hidden && <span className="text-muted">Đã ẩn khỏi thống kê</span>}
                      {can(store, "manager") && (
                        <button className="tap cursor-pointer font-medium text-accent hover:underline" onClick={() => toggleHidden(r)}>
                          {r.hidden ? "Tính lại vào thống kê" : "Ẩn khỏi thống kê"}
                        </button>
                      )}
                    </div>
                  )}
                  {(r.aspects.length > 0 || (r.analysis && can(store, "manager"))) && (
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
                      {r.aspects.map((a) => <AspectChip key={a.aspect} label={ASPECT_LABEL[a.aspect] ?? a.aspect} sentiment={a.sentiment} corrected={a.corrected} />)}
                      {r.analysis && can(store, "manager") && <AspectEditor storeId={store!.id} review={r} onSaved={replace} />}
                    </div>
                  )}
                  {(r.status || isComplaint(r)) && <HandlingBox storeId={store!.id} review={r} onSaved={replace} />}
                  <ReplyBox storeId={store!.id} review={r} onSaved={replace} />
                </td>
                <td className="text-xs text-muted md:py-3 md:pr-4 md:text-sm">{SOURCE_LABEL[r.source] ?? r.source}</td>
                <td className="num text-xs text-muted md:py-3 md:pr-4 md:text-right md:text-sm md:text-ink">
                  {r.rating ? <>{r.rating}<span className="text-muted">/5</span></> : <span className="text-muted">—</span>}
                </td>
                <td className="num text-xs text-muted md:py-3 md:pr-4 md:text-right md:text-sm">{formatDate(r.created_at)}</td>
                {/* đang lọc theo cảm xúc thì mọi dòng giống nhau, bỏ cột để không thành một dải pill đỏ */}
                {!sentiment && (
                  <td className="ml-auto md:ml-0 md:py-3">
                    {r.analysis ? <SentimentBadge sentiment={r.analysis.sentiment} /> : <span className="text-xs text-muted">Đang phân tích…</span>}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {hasMore && reviews && (
        <div className="mt-4 border-t border-rule pt-4 text-center">
          <button className="btn" onClick={() => fetchPage(reviews[reviews.length - 1].id)}>
            Tải thêm 50 đánh giá
          </button>
        </div>
      )}
    </div>
  );
}

// giống bộ lọc complaint=true của backend: review tiêu cực hoặc có khía cạnh bị chê
const isComplaint = (r: Review) => r.analysis?.sentiment === "negative" || r.aspects.some((a) => a.sentiment === "negative");

// Tab cảm xúc: một gạch dưới duy nhất trượt tới tab đang chọn (đo vị trí, di chuyển bằng transform)
function Tabs({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const nav = useRef<HTMLElement>(null);
  const [bar, setBar] = useState<{ x: number; w: number } | null>(null);
  useLayoutEffect(() => {
    const measure = () => {
      const el = nav.current?.querySelector<HTMLElement>("[aria-pressed=true]");
      if (el) setBar({ x: el.offsetLeft, w: el.offsetWidth });
    };
    measure();
    const ro = new ResizeObserver(measure); // font tải xong hoặc đổi cỡ màn hình làm tab đổi rộng
    if (nav.current) ro.observe(nav.current);
    return () => ro.disconnect();
  }, [value]);
  return (
    <nav ref={nav} aria-label="Lọc theo cảm xúc" className="relative mt-5 flex gap-6 overflow-x-auto overflow-y-hidden border-b border-border">
      {TABS.map(([v, label]) => {
        const active = value === v;
        return (
          <button key={v} onClick={() => onChange(v)} aria-pressed={active}
            className={`cursor-pointer pt-3 pb-2.5 text-sm md:pt-0 whitespace-nowrap transition-colors duration-150 ${
              active ? "font-medium text-ink" : "text-muted hover:text-ink"}`}>
            {label}
          </button>
        );
      })}
      <span aria-hidden className={`absolute bottom-0 left-0 h-0.5 w-px origin-left bg-ink ${bar ? "transition-transform duration-300 ease-[var(--ease)]" : "opacity-0"}`}
        style={bar ? { transform: `translateX(${bar.x}px) scaleX(${bar.w})` } : undefined} />
    </nav>
  );
}
