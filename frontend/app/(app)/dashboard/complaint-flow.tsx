"use client";

// Lời chê đi về đâu: nguồn -> khía cạnh bị chê -> đã xử lý chưa. Một hình trả lời "chê từ đâu, về chuyện gì, còn tồn bao nhiêu".
import { EChart, TOOLTIP, type EOption } from "@/components/echart";
import type { Summary } from "@/lib/api";
import { ASPECT_LABEL, SOURCE_COLOR, SOURCE_LABEL, STATUS_LABEL } from "@/lib/labels";
import { useRouter } from "next/navigation";
import { useMemo } from "react";

const MIN_FLOW = 5; // ít lượt chê quá thì hình luồng chỉ còn vài sợi lẻ
const NEUTRAL = "#5d5f60"; // khía cạnh chỉ là chặng giữa, tên đã ghi sẵn: không cần màu riêng
const STATUS = [
  { key: "todo", label: "Chưa xử lý", color: "#b3362b" },
  { key: "doing", label: STATUS_LABEL.doing, color: "#b97a00" },
  { key: "done", label: STATUS_LABEL.done, color: "#2f70bb" },
];
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`); // nguồn lấy từ cột source của file nhập
// viền trắng quanh chữ: tên khía cạnh nằm đè lên các dải màu
const LABEL = { fontSize: 13, color: "#131416", textBorderColor: "#ffffff", textBorderWidth: 3 };
const sourceName = (s: string) => SOURCE_LABEL[s] ?? s;
const aspectName = (a: string) => ASPECT_LABEL[a] ?? a;

// cộng dồn theo một khóa, nhiều nhất đứng trước
function totals(flow: Summary["complaint_flow"], key: "source" | "aspect") {
  const m = new Map<string, number>();
  flow.forEach((f) => m.set(f[key], (m.get(f[key]) ?? 0) + f.count));
  return [...m].sort((a, b) => b[1] - a[1]);
}

export function ComplaintFlow({ flow, since }: { flow: Summary["complaint_flow"]; since: string | null }) {
  const router = useRouter();
  const view = useMemo(() => {
    const sources = totals(flow, "source"), aspects = totals(flow, "aspect");
    const total = flow.reduce((s, f) => s + f.count, 0);
    const cell = (a: string, st: string) => flow.filter((f) => f.aspect === a && f.status === st).reduce((s, f) => s + f.count, 0);
    const statuses = STATUS.map((s) => ({ ...s, count: flow.filter((f) => f.status === s.key).reduce((n, f) => n + f.count, 0) }));
    return { sources, aspects, total, cell, statuses };
  }, [flow]);
  const { sources, aspects, total, cell, statuses } = view;

  const option = useMemo<EOption>(() => {
    const names: Record<string, string> = {};
    const node = (id: string, label: string, value: number, color: string, position: "left" | "right") => {
      names[id] = label;
      return { name: id, value, itemStyle: { color }, label: { position, formatter: `{n|${label}}  {v|${value}}` } };
    };
    const links = new Map<string, { source: string; target: string; value: number; lineStyle: object }>();
    const add = (source: string, target: string, value: number, color: string) => {
      const k = `${source}>${target}`;
      const l = links.get(k);
      if (l) l.value += value;
      else links.set(k, { source, target, value, lineStyle: { color } });
    };
    flow.forEach((f) => {
      add(`s:${f.source}`, `a:${f.aspect}`, f.count, SOURCE_COLOR[f.source] ?? NEUTRAL);
      add(`a:${f.aspect}`, `t:${f.status}`, f.count, STATUS.find((s) => s.key === f.status)!.color);
    });
    const data = [
      ...sources.map(([s, n]) => node(`s:${s}`, sourceName(s), n, SOURCE_COLOR[s] ?? NEUTRAL, "left")),
      ...aspects.map(([a, n]) => node(`a:${a}`, aspectName(a), n, NEUTRAL, "right")),
      ...statuses.filter((s) => s.count).map((s) => node(`t:${s.key}`, s.label, s.count, s.color, "right")),
    ];
    return {
      tooltip: {
        ...TOOLTIP, trigger: "item",
        formatter: (p: { dataType: string; name: string; value: number; data: { source: string; target: string } }) => (p.dataType === "edge"
          ? `${esc(names[p.data.source])} → ${esc(names[p.data.target])}: <b>${p.value}</b> lượt chê`
          : `<b>${esc(names[p.name])}</b>: ${p.value} lượt chê (${Math.round((p.value / total) * 100)}%)`),
      },
      series: [{
        type: "sankey", left: 118, right: 128, top: 8, bottom: 8, nodeWidth: 14, nodeGap: 14, layoutIterations: 0, draggable: false,
        emphasis: { focus: "adjacency", lineStyle: { opacity: 0.62 } },
        itemStyle: { borderWidth: 0, borderRadius: 3 },
        lineStyle: { opacity: 0.3, curveness: 0.5 },
        label: { color: "#131416", rich: { n: { ...LABEL }, v: { ...LABEL, fontWeight: 600 } } },
        data, links: [...links.values()],
      }],
    };
  }, [flow, sources, aspects, statuses, total]);

  if (total < MIN_FLOW) return null;

  const todo = statuses[0].count;
  // khía cạnh còn tồn nhiều lời chê nhất: việc nên làm trước
  const backlog = aspects.map(([a]) => ({ a, n: cell(a, "todo") })).sort((x, y) => y.n - x.n)[0];
  const open = (p: { data: unknown }) => {
    const d = p.data as { name?: string; source?: string; target?: string };
    const q = new URLSearchParams({ hidden: "false" });
    if (since) q.set("date_from", since);
    for (const id of d.name ? [d.name] : [d.source!, d.target!]) {
      const [kind, value] = [id[0], id.slice(2)];
      q.set(kind === "s" ? "source" : kind === "a" ? "aspect" : "status", value);
    }
    if (q.has("aspect")) q.set("sentiment", "negative"); // có khía cạnh: lọc đúng lượt chê khía cạnh đó
    else q.set("complaint", "true");
    router.push(`/reviews?${q}`);
  };
  const summary = `${total} lượt chê; ${statuses.map((s) => `${s.label} ${s.count}`).join(", ")}; nhiều nhất ${aspectName(aspects[0][0])} ${aspects[0][1]} lượt`;

  return (
    <section className="panel px-5 pt-4 pb-4">
      <h2 className="heading">Lời chê đi về đâu</h2>
      <p className="text-xs text-muted">Từ nguồn, qua khía cạnh bị chê, tới việc quán đã xử lý chưa. Dải càng dày càng nhiều lượt chê; một đánh giá chê hai khía cạnh tính hai lượt. Bấm vào dải để đọc đánh giá.</p>
      <p className="mt-3 text-[15px]">
        {todo
          ? <>Còn <b className="font-medium">{todo}/{total}</b> lượt chê chưa xử lý{backlog.n ? <>, tồn nhiều nhất ở <b className="font-medium">{aspectName(backlog.a)}</b> ({backlog.n} lượt)</> : null}.</>
          : <>Cả {total} lượt chê đều đã có người xử lý.</>}
      </p>
      <div tabIndex={0} role="group" aria-label="Biểu đồ, cuộn ngang để xem hết" className="mt-2 overflow-x-auto md:overflow-visible"><div className="min-w-[520px]">
        <EChart option={option} height={Math.max(300, aspects.length * 58)} label={summary} onClick={open} />
      </div></div>
      <details className="mt-2 text-sm">
        <summary className="tap cursor-pointer text-muted hover:text-ink">Xem bảng số liệu</summary>
        <div className="mt-2 overflow-x-auto">
          <table className="num w-full min-w-[420px] text-sm">
            <thead className="text-xs text-muted">
              <tr>
                <th scope="col" className="py-1.5 text-left font-normal">Khía cạnh</th>
                {STATUS.map((s) => <th key={s.key} scope="col" className="px-2 py-1.5 text-right font-normal">{s.label}</th>)}
                <th scope="col" className="py-1.5 pl-2 text-right font-normal">Tổng</th>
              </tr>
            </thead>
            <tbody>
              {aspects.map(([a, n]) => (
                <tr key={a} className="border-t border-rule">
                  <th scope="row" className="py-1.5 text-left font-medium">{aspectName(a)}</th>
                  {STATUS.map((s) => <td key={s.key} className="px-2 py-1.5 text-right">{cell(a, s.key)}</td>)}
                  <td className="py-1.5 pl-2 text-right font-medium">{n}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
