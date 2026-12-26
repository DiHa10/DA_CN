"use client";

// Khía cạnh × tuần × tỉ lệ chê: một hình cho thấy vấn đề nằm ở đâu và bắt đầu từ khi nào.
import { BAR3D, Chart3D, LEVEL_INK, levelLegend, scene3D } from "@/components/chart3d";
import { AXIS_TEXT, EChart, TOOLTIP, type EOption } from "@/components/echart";
import type { Summary } from "@/lib/api";
import { ASPECT_LABEL } from "@/lib/labels";
import { wilson } from "@/lib/stats";
import { useRouter } from "next/navigation";
import { useMemo } from "react";

const MIN_MENTIONS = 3; // ô ít lượt nhắc hơn thì tỉ lệ không nói lên gì, không vẽ
const MAX_WEEKS = 12;
const weekLabel = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
const addDays = (iso: string, n: number) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * 864e5).toISOString().slice(0, 10);

export function AspectWeekChart({ data }: { data: Summary }) {
  const router = useRouter();
  const { weeks, aspects, cells, worst } = useMemo(() => {
    const weeks = data.trend.slice(-MAX_WEEKS).map((w) => ({ start: w.week_start, aspects: w.aspects ?? {} })); // backend cũ chưa gửi aspects
    const aspects = data.aspects.map((a) => a.aspect).filter((a) => ASPECT_LABEL[a]);
    const cells = weeks.flatMap((w, x) => aspects.flatMap((a, y) => {
      const c = w.aspects[a];
      return c && c.mentions >= MIN_MENTIONS ? [{ x, y, pct: Math.round((c.negative / c.mentions) * 100), ...c }] : [];
    }));
    // nặng nhất theo cận dưới khoảng tin cậy, từ 5 lượt nhắc: 8/13 lượt đáng lo hơn 3/3 lượt
    const worst = cells.filter((c) => c.negative > 0 && c.mentions >= 5)
      .reduce<(typeof cells)[number] | null>((m, c) => (!m || wilson(c.negative, c.mentions)[0] > wilson(m.negative, m.mentions)[0] ? c : m), null);
    return { weeks, aspects, cells, worst };
  }, [data]);

  const names = aspects.map((a) => ASPECT_LABEL[a]);
  const labels = weeks.map((w) => weekLabel(w.start));
  const tip = (x: number, y: number) => {
    const c = weeks[x].aspects[aspects[y]];
    return `<b>${names[y]}, tuần ${labels[x]}</b><br/>Chê ${c.negative}/${c.mentions} lượt nhắc (${Math.round((c.negative / c.mentions) * 100)}%)`;
  };

  const option = useMemo<EOption>(() => ({
    tooltip: { ...TOOLTIP, formatter: (p: { value: number[] }) => tip(p.value[0], p.value[1]) },
    visualMap: levelLegend(2),
    // máy quay lại gần, khung dời lên để nhãn trục dưới không chạm chú giải
    grid3D: { ...scene3D(Math.max(70, weeks.length * 11), Math.max(36, aspects.length * 13), 0.9), top: -80 },
    xAxis3D: { type: "category", data: labels, name: "" },
    yAxis3D: { type: "category", data: names, name: "" },
    zAxis3D: { type: "value", min: 0, max: 100, name: "", axisLabel: { formatter: "{value}%" } },
    series: [{ ...BAR3D, barSize: 7, data: cells.map((c) => ({ value: [c.x, c.y, c.pct] })) }],
  }), [cells]); // eslint-disable-line react-hooks/exhaustive-deps -- các phần còn lại suy ra cùng cells

  const flat = useMemo<EOption>(() => ({
    grid: { left: 4, right: 4, top: 4, bottom: 36, containLabel: true },
    tooltip: { ...TOOLTIP, formatter: (p: { value: number[] }) => tip(p.value[0], p.value[1]) },
    visualMap: levelLegend(2),
    xAxis: { type: "category", data: labels, axisLine: { show: false }, axisTick: { show: false }, axisLabel: AXIS_TEXT },
    yAxis: { type: "category", data: names, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { ...AXIS_TEXT, color: "#131416" } },
    series: [{
      type: "heatmap", itemStyle: { borderColor: "#ffffff", borderWidth: 3, borderRadius: 4 },
      data: cells.map((c) => ({ value: [c.x, c.y, c.pct], label: { show: true, fontSize: 11, color: c.pct >= 50 ? "#ffffff" : LEVEL_INK, formatter: `${c.pct}%` } })),
    }],
  }), [cells]); // eslint-disable-line react-hooks/exhaustive-deps -- các phần còn lại suy ra cùng cells

  if (weeks.length < 2 || cells.length < 4) return null; // quá ít dữ liệu thì hình 3D chỉ còn vài cột lẻ

  const open = (p: { data?: unknown; value?: unknown }) => {
    const [x, y] = ((p.data as { value?: number[] })?.value ?? (p.value as number[]));
    const w = weeks[x].start;
    const from = data.since && data.since > w ? data.since : w; // tuần đầu có thể bị cắt ở mốc "từ ngày": mở đúng số lượt đang hiện
    router.push(`/reviews?aspect=${aspects[y]}&sentiment=negative&hidden=false&date_from=${from}&date_to=${addDays(w, 6)}`);
  };
  const summary = `Tỉ lệ chê theo khía cạnh và tuần, ${weeks.length} tuần gần nhất${worst ? `; nặng nhất ${names[worst.y]} tuần ${labels[worst.x]}, ${worst.pct}%` : ""}`;

  return (
    <section className="panel px-5 pt-4 pb-4">
      <h2 className="heading">Vấn đề nằm ở đâu, bắt đầu từ khi nào</h2>
      <p className="text-xs text-muted">Cột càng cao, càng đỏ thì tỉ lệ chê càng lớn. Chỉ vẽ ô từ {MIN_MENTIONS} lượt nhắc. Bấm vào cột để đọc đánh giá của tuần đó.</p>
      {worst && (
        <p className="mt-3 text-[15px]">
          Nặng nhất: <b className="font-medium">{names[worst.y]}</b> tuần {labels[worst.x]}, chê {worst.pct}% ({worst.negative}/{worst.mentions} lượt nhắc).
        </p>
      )}
      <div className="mt-2">
        <Chart3D option={option} height={510} label={summary} onClick={open}
          flat={<EChart option={flat} height={56 + aspects.length * 42} label={summary} onClick={open} />} />
      </div>
    </section>
  );
}
