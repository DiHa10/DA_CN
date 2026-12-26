"use client";

// Dán link Google Maps, chờ Apify lấy đánh giá, kiểm tra đúng quán rồi mới nhập.
import { Busy } from "@/components/dots";
import { SectionRow, StatusLine } from "@/components/section-row";
import { api, json } from "@/lib/api";
import Link from "next/link";
import { useEffect, useState } from "react";

type Job = {
  id: number; status: "running" | "ready" | "importing" | "imported" | "failed"; url: string;
  place_name: string | null; found: number; imported: number; skipped: number; error: string | null;
};

const SIZES = [100, 200, 500];
const POLL_MS = 5000;

export function GoogleImport({ storeId, storeName }: { storeId: number; storeName: string }) {
  const base = `/stores/${storeId}/google-import`;
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [url, setUrl] = useState("");
  const [size, setSize] = useState(200);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api<{ configured: boolean; job: Job | null }>(base).then((d) => {
      if (!alive) return;
      setConfigured(d.configured);
      setJob(d.job);
      if (d.job) setUrl(d.job.url); // lần sau lấy đánh giá mới của cùng quán khỏi phải dán lại
    }, (e) => alive && setError(e.message));
    return () => { alive = false; };
  }, [base]);

  // còn chạy thì hỏi định kỳ; rời trang rồi quay lại vẫn tiếp tục vì trạng thái nằm ở backend
  const runningId = job?.status === "running" || job?.status === "importing" ? job.id : null;
  useEffect(() => {
    if (runningId === null) return;
    const t = setInterval(() => { api<Job>(`${base}/${runningId}`).then(setJob, () => {}); }, POLL_MS);
    return () => clearInterval(t);
  }, [base, runningId]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError((err as Error).message);
    }
    setBusy(false);
  }

  const start = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => setJob(await api<Job>(base, json("POST", { url, max_reviews: size }))));
  };
  const confirm = () => run(async () => setJob(await api<Job>(`${base}/${job!.id}/confirm`, { method: "POST" })));
  const discard = () => run(async () => {
    await api(`${base}/${job!.id}`, { method: "DELETE" });
    setJob(null);
  });

  return (
    <SectionRow title="Lấy từ Google Maps" description={<>
      <p>Dán link của quán trên Google Maps, hệ thống tự lấy các đánh giá mới nhất, tối đa 500 đánh giá mỗi lần.</p>
      <p>Chỉ lấy nội dung, số sao và ngày đăng, không lấy tên người viết. Đánh giá đã có sẽ được bỏ qua.</p>
    </>}>
      {configured === null && !error ? <p className="text-sm text-muted">Đang tải…</p>
        : configured === false ? (
          <p className="text-sm text-muted">
            Chưa bật. Thêm dòng <code className="text-ink">APIFY_TOKEN=token_của_bạn</code> vào file <code className="text-ink">.env</code> ở thư mục dự án rồi tải lại trang này.
          </p>
        ) : job?.status === "running" ? (
          <div role="status" className="space-y-1">
            <p className="font-medium"><Busy text="Đang lấy đánh giá từ Google Maps" /></p>
            <p className="text-sm text-muted">Thường mất vài phút. Bạn có thể rời trang này, kết quả vẫn được giữ lại.</p>
          </div>
        ) : job?.status === "ready" || job?.status === "importing" ? (
          <div className="space-y-4">
            <div>
              <p>Tìm thấy <b className="font-medium">{job.found}</b> đánh giá có nội dung của <b className="font-medium">{job.place_name ?? "địa điểm này"}</b>.</p>
              <p className="mt-1 text-sm text-muted">Kiểm tra đúng quán trước khi nhập vào {storeName}.</p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <button type="button" onClick={confirm} disabled={busy || job.status === "importing"} className="btn btn-primary">
                {busy || job.status === "importing" ? <Busy text="Đang nhập" /> : `Nhập ${job.found} đánh giá`}
              </button>
              <button type="button" onClick={discard} disabled={busy || job.status === "importing"} className="btn">Bỏ qua</button>
              <StatusLine status={error ? { ok: false, text: error } : null} />
            </div>
          </div>
        ) : (
          <form onSubmit={start} className="space-y-4">
            <div>
              <label htmlFor="maps-url" className="label">Link Google Maps của quán</label>
              <input id="maps-url" type="url" required maxLength={2000} value={url} onChange={(e) => setUrl(e.target.value)} autoComplete="off"
                placeholder="https://www.google.com/maps/place/..." className="input" />
            </div>
            <div>
              <label htmlFor="maps-size" className="label">Số đánh giá tối đa</label>
              <select id="maps-size" value={size} onChange={(e) => setSize(Number(e.target.value))} className="input">
                {SIZES.map((n) => <option key={n} value={n}>{n} đánh giá mới nhất</option>)}
              </select>
            </div>
            <div className="flex flex-wrap items-center gap-4">
              <button disabled={busy} className="btn btn-primary">{busy ? <Busy text="Đang gửi" /> : "Lấy đánh giá"}</button>
              <StatusLine status={error ? { ok: false, text: error } : job?.status === "failed" ? { ok: false, text: job.error ?? "Không lấy được đánh giá." } : null} />
              {!error && job?.status === "imported" && (
                <p role="status" className="text-sm text-positive">
                  Đã nhập {job.imported} đánh giá, bỏ qua {job.skipped} đánh giá đã có.{" "}
                  <Link href="/reviews?source=google" className="font-medium underline">Xem đánh giá</Link>
                </p>
              )}
            </div>
          </form>
        )}
      {configured === null && error && <StatusLine status={{ ok: false, text: error }} />}
    </SectionRow>
  );
}
