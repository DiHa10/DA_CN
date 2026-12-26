"use client";

import { BAR3D, Chart3D, levelLegend, scene3D } from "@/components/chart3d";
import { AXIS_TEXT, EChart, GRID_LINE, TOOLTIP, type EOption } from "@/components/echart";
import { useStores } from "@/components/store-context";
import { api, type Compare } from "@/lib/api";
import { ASPECT_LABEL, formatNum, SENTIMENT_COLOR, SERIES } from "@/lib/labels";
import { bridgeGaps } from "@/lib/stats";
import { useEffect, useMemo, useState } from "react";
import { ciText, CompareTable, MIN_MENTIONS, surelyWorse, type Rate } from "./compare-table";

export default function ComparePage() {
  const { select } = useStores();
  const [data, setData] = useState<Compare | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Compare>("/stores/compare").then(setData, (e) => setError(e.message));
  }, []);

  if (error) return <p role="alert" className="text-negative">{error}</p>;
  if (!data) return <p className="text-muted">Đang tải…</p>;

  // chỉ những khía cạnh có dữ liệu ở ít nhất một chi nhánh, theo thứ tự cố định
  const aspects = Object.keys(ASPECT_LABEL).filter((a) => data.overall.aspects[a]?.mentions);

  return (
    <div>
      <h1 className="title">So sánh chi nhánh</h1>
      <p className="mt-1 text-[15px] text-muted">
        Tỉ lệ đánh giá tiêu cực {data.days} ngày qua, đặt các chi nhánh cạnh nhau.
      </p>

      {data.overall.mentions ? (
        <>
          <CompareCharts data={data} aspects={aspects} />

          <h2 className="heading mt-8 mb-2">Bảng số liệu</h2>
          <CompareTable data={data} aspects={aspects} onSelect={select} />
        </>
      ) : (
        <p className="mt-5 rounded-lg border border-dashed border-control px-4 py-3 text-sm text-muted">
          Chưa có đánh giá nào trong {data.days} ngày qua để so sánh.
        </p>
      )}
    </div>
  );
}

const pctOf = (r: Rate | undefined) => (r?.negative_rate == null ? null : Math.round(r.negative_rate * 1000) / 10);
const esc = (t: string) => t.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`); // tên quán do người dùng đặt
const color = (i: number) => SERIES[i % SERIES.length]; // màu theo thứ tự quán trong danh sách, không theo hạng

// Ba câu hỏi của người quản lý nhiều quán: quán nào bị chê nhiều nhất, mỗi quán mạnh/yếu ở đâu, khía cạnh nào lệch giữa các quán
function CompareCharts({ data, aspects }: { data: Compare; aspects: string[] }) {
  const overall = pctOf(data.overall);
  const ranked = [...data.stores].filter((s) => s.mentions).sort((a, b) => (b.negative_rate ?? 0) - (a.negative_rate ?? 0));

  const ranking = useMemo<EOption>(() => ({
    grid: { left: 8, right: 56, top: 24, bottom: 8, containLabel: true },
    tooltip: { ...TOOLTIP, trigger: "item", formatter: (p: { dataIndex: number }) => {
      const s = ranked[p.dataIndex];
      return `<b>${esc(s.name)}</b><br/>Tiêu cực ${formatNum(pctOf(s) ?? 0)}% trên ${s.mentions} đánh giá<br/>Khoảng tin cậy 95%: ${ciText(s)}`;
    } },
    // không in số trên trục: mỗi thanh đã có số, và trên điện thoại các mốc % chồng lên nhau
    xAxis: { type: "value", max: 100, splitLine: GRID_LINE, axisLabel: { show: false } },
    yAxis: { type: "category", inverse: true, data: ranked.map((s) => s.name), axisTick: { show: false }, axisLine: { show: false },
      axisLabel: { ...AXIS_TEXT, color: "#131416", fontSize: 13, width: 120, overflow: "truncate" } },
    series: [{
      type: "bar", barWidth: 14, data: ranked.map((s) => ({
        value: pctOf(s),
        // tệ hơn mức chung: đỏ; còn lại xám, để quán cần chú ý nổi lên
        itemStyle: {
          color: data.overall.negative_rate != null && surelyWorse(s, data.overall.negative_rate) ? SENTIMENT_COLOR.negative : "#9a9c9f",
          opacity: s.mentions >= MIN_MENTIONS ? 1 : 0.35, borderRadius: [0, 3, 3, 0],
        },
      })),
      label: { show: true, position: "right", color: "#131416", fontSize: 12, formatter: (p: { value: number }) => `${formatNum(p.value)}%` },
      markLine: overall === null ? undefined : { silent: true, symbol: "none", lineStyle: { color: "#5d5f60", type: "dashed" },
        label: { formatter: `Chung ${formatNum(overall)}%`, position: "start", color: "#5d5f60", fontSize: 11 }, data: [{ xAxis: overall }] },
    }],
  }), [data]); // eslint-disable-line react-hooks/exhaustive-deps -- ranked, overall suy ra từ data

  const grouped = useMemo<EOption>(() => ({
    grid: { left: 8, right: 8, top: 36, bottom: 8, containLabel: true },
    legend: { top: 0, right: 0, itemWidth: 12, itemHeight: 8, textStyle: AXIS_TEXT, type: "scroll" },
    tooltip: {
      ...TOOLTIP, trigger: "axis", axisPointer: { type: "shadow", shadowStyle: { color: "rgba(19,20,22,0.04)" } }, // taste-skill-ignore: dải tô cột đang rê chuột
      formatter: (ps: { dataIndex: number }[]) => {
        const a = aspects[ps[0].dataIndex];
        return `<b>${ASPECT_LABEL[a]}</b><br/>` + data.stores.map((s, i) => {
          const r = s.aspects[a];
          return `<span style="color:${color(i)}">●</span> ${esc(s.name)}: ${r?.mentions ? `${formatNum(pctOf(r) ?? 0)}% (${r.mentions} lượt, khoảng ${ciText(r)})` : "chưa có"}`;
        }).join("<br/>");
      },
    },
    xAxis: { type: "category", data: aspects.map((a) => ASPECT_LABEL[a]), axisTick: { show: false }, axisLine: { lineStyle: { color: "#e6e4df" } }, axisLabel: { ...AXIS_TEXT, color: "#131416", interval: 0, width: 56, overflow: "break" } }, // đủ 6 tên, màn hẹp thì xuống dòng
    yAxis: { type: "value", max: 100, splitLine: GRID_LINE, axisLabel: { ...AXIS_TEXT, formatter: "{value}%" } },
    series: data.stores.map((s, i) => ({
      name: s.name, type: "bar", barMaxWidth: 18, barGap: "15%",
      // ít hơn MIN_MENTIONS lượt: tỉ lệ chưa đáng tin, vẽ nhạt
      data: aspects.map((a) => ({ value: pctOf(s.aspects[a]) ?? 0, itemStyle: { opacity: (s.aspects[a]?.mentions ?? 0) >= MIN_MENTIONS ? 1 : 0.35 } })),
      itemStyle: { color: color(i), borderRadius: [3, 3, 0, 0] },
    })),
  }), [data, aspects]);

  // quán × khía cạnh × tỉ lệ chê: nhìn một hình thấy quán nào yếu ở khía cạnh nào
  const grouped3d = useMemo<EOption>(() => ({
    tooltip: { ...TOOLTIP, formatter: (p: { value: number[] }) => {
      const s = data.stores[p.value[1]], r = s.aspects[aspects[p.value[0]]];
      return `<b>${esc(s.name)}</b><br/>${ASPECT_LABEL[aspects[p.value[0]]]}: chê ${formatNum(pctOf(r) ?? 0)}% trên ${r.mentions} lượt nhắc<br/>Khoảng tin cậy 95%: ${ciText(r)}`;
    } },
    visualMap: levelLegend(2),
    grid3D: scene3D(Math.max(70, aspects.length * 18), Math.max(30, data.stores.length * 20), 0.88), // khung rộng cả trang nên đưa máy quay lại gần
    xAxis3D: { type: "category", data: aspects.map((a) => ASPECT_LABEL[a]), name: "" },
    yAxis3D: { type: "category", data: data.stores.map((s) => (s.name.length > 18 ? `${s.name.slice(0, 17)}…` : s.name)), name: "" },
    zAxis3D: { type: "value", min: 0, max: 100, name: "", axisLabel: { formatter: "{value}%" } },
    series: [{
      ...BAR3D, barSize: 12,
      data: data.stores.flatMap((s, y) => aspects.flatMap((a, x) => {
        const r = s.aspects[a];
        return r && r.mentions >= MIN_MENTIONS ? [{ value: [x, y, pctOf(r) ?? 0] }] : [];
      })),
    }],
  }), [data, aspects]);

  const worst = ranked[0];
  const groupedLabel = aspects.map((a) => `${ASPECT_LABEL[a]}: ${data.stores.map((s) => `${s.name} ${pctOf(s.aspects[a]) ?? "chưa có"}%`).join(", ")}`).join("; ");
  return (
    <div className="mt-5 space-y-6">
      <section className="panel px-5 pt-4 pb-3">
        <h2 className="heading">Quán nào bị chê nhiều nhất</h2>
        <p className="text-xs text-muted">
          {worst ? <>Cao nhất: <b className="font-medium text-ink">{worst.name}</b> {formatNum(pctOf(worst) ?? 0)}%. </> : null}
          Đỏ: chắc chắn tệ hơn mức chung (cả khoảng tin cậy 95% nằm trên nét đứt); nhạt: dưới {MIN_MENTIONS} lượt nhắc
        </p>
        <EChart option={ranking} height={40 + ranked.length * 34}
          label={ranked.map((s) => `${s.name}: tiêu cực ${formatNum(pctOf(s) ?? 0)}%`).join("; ")} />
      </section>
      <section className="panel px-5 pt-4 pb-4">
        <h2 className="heading">Mỗi quán mạnh, yếu ở đâu</h2>
        <p className="text-xs text-muted">
          Số trên mỗi trục: tỉ lệ lượt nhắc không bị chê, hình càng rộng càng tốt. Nét đứt xám: mức chung của mọi quán. Dấu gạch: dưới {MIN_MENTIONS} lượt nhắc, chưa đủ để kết luận.
        </p>
        <div className="mt-4 grid gap-x-8 gap-y-6 md:grid-cols-2">
          {data.stores.map((s, i) => (s.mentions ? <StoreRadar key={s.id} store={s} overall={data.overall} aspects={aspects} tone={color(i)} /> : null))}
        </div>
      </section>
      <section className="panel px-5 pt-4 pb-3">
        <h2 className="heading">Tỉ lệ chê từng khía cạnh, theo quán</h2>
        <p className="mb-2 text-xs text-muted">Cột càng cao, càng đỏ thì tỉ lệ chê càng lớn. Dưới {MIN_MENTIONS} lượt nhắc: bản 3D không vẽ, bản 2D vẽ nhạt vì tỉ lệ chưa đáng tin.</p>
        <Chart3D option={grouped3d} height={420} label={groupedLabel} flat={<EChart option={grouped} height={300} label={groupedLabel} />} />
      </section>
    </div>
  );
}

// tỉ lệ "không bị chê"; ít lượt nhắc quá thì để trống: 1 lượt chê không có nghĩa khía cạnh đó tệ 100%
const praised = (r: Rate | undefined) => (r && r.mentions >= MIN_MENTIONS && r.negative_rate !== null ? Math.round((1 - r.negative_rate) * 100) : null);

// Mỗi quán một hình trên cùng các trục, đặt cạnh mức chung: bốn hình chồng nhau thì không đọc được quán nào
function StoreRadar({ store, overall, aspects, tone }: { store: Compare["stores"][number]; overall: Compare["overall"]; aspects: string[]; tone: string }) {
  const rows = aspects.map((a) => ({ a, name: ASPECT_LABEL[a], value: praised(store.aspects[a]), mentions: store.aspects[a]?.mentions ?? 0 }));
  const known = rows.filter((r) => r.value !== null).sort((x, y) => y.value! - x.value!);
  const [best, weakest] = [known[0], known[known.length - 1]];
  const shape = bridgeGaps(rows.map((r) => r.value));
  const usual = bridgeGaps(aspects.map((a) => praised(overall.aspects[a])));

  const option = useMemo<EOption>(() => ({
    tooltip: {
      ...TOOLTIP, trigger: "item",
      formatter: () => `<b>${esc(store.name)}</b><br/>` + rows.map((r) => `${r.name}: ${r.value === null ? `chưa đủ lượt nhắc (${r.mentions})` : `${r.value}% không bị chê, ${r.mentions} lượt`}`).join("<br/>"),
    },
    radar: {
      radius: "60%", center: ["50%", "53%"], splitNumber: 4, axisNameGap: 10,
      indicator: rows.map((r) => ({ name: r.name, max: 100 })),
      axisName: {
        formatter: (name?: string) => {
          const v = rows.find((r) => r.name === name)?.value;
          return `{n|${name}}\n{${v === null ? "m" : "v"}|${v === null ? "–" : `${v}%`}}`;
        },
        rich: {
          n: { fontSize: 13, color: "#5d5f60", lineHeight: 18, align: "center" },
          v: { fontSize: 16, fontWeight: 600, color: "#131416", lineHeight: 20, align: "center" },
          m: { fontSize: 14, color: "#8f9195", lineHeight: 20, align: "center" },
        },
      },
      splitLine: { lineStyle: { color: "#e6e4df" } }, splitArea: { show: false }, axisLine: { lineStyle: { color: "#e6e4df" } },
    },
    series: [{
      type: "radar",
      symbol: "none", // không chấm đỉnh: điểm bắc qua trục thiếu không phải số liệu thật
      data: [
        ...(usual ? [{ name: "Mức chung", value: usual, lineStyle: { color: "#8f9195", width: 1.5, type: "dashed" } }] : []),
        ...(shape ? [{ name: store.name, value: shape, lineStyle: { color: tone, width: 2.5 }, itemStyle: { color: tone }, areaStyle: { color: tone, opacity: 0.18 } }] : []),
      ],
    }],
  }), [store, overall, aspects, tone]); // eslint-disable-line react-hooks/exhaustive-deps -- rows suy ra từ store và aspects

  return (
    <div className="min-w-0">
      <h3 className="flex items-center gap-2 text-[15px] font-medium">
        <i aria-hidden className="size-2.5 shrink-0 rounded-full" style={{ background: tone }} />
        <span className="truncate" title={store.name}>{store.name}</span>
      </h3>
      <p className="mt-0.5 text-[13px] text-muted">
        {known.length < 2 ? "Chưa đủ lượt nhắc để so sánh các khía cạnh."
          : best.value === weakest.value ? <>Các khía cạnh đủ dữ liệu đều ở mức <b className="font-medium text-ink">{best.value}%</b>.</>
          : <>Mạnh nhất: <b className="font-medium text-ink">{best.name} {best.value}%</b>. Yếu nhất: <b className="font-medium text-ink">{weakest.name} {weakest.value}%</b>.</>}
      </p>
      <EChart option={option} height={360}
        label={`${store.name}: ${rows.map((r) => `${r.name} ${r.value === null ? "chưa đủ lượt nhắc" : `${r.value}% không bị chê`}`).join(", ")}`} />
    </div>
  );
}
