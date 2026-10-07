import type { RankedTopic } from "../rank";
import type { TopicScores } from "../types";

const SERIES = ["#1e4d8c", "#8a5a00", "#1d6b45", "#5c3d8a", "#8f1d1d"];

const SATURATION_COLOR = ["#1d6b45", "#3f8f62", "#8a5a00", "#a33b16", "#8f1d1d"];

interface Axis {
  name: string;
  lines: [string, string];
  read: (scores: TopicScores) => number;
}

const AXES: Axis[] = [
  { name: "Novelty confidence", lines: ["Novelty", "confidence"], read: (scores) => scores.novelty },
  {
    name: "Research significance",
    lines: ["Research", "significance"],
    read: (scores) => scores.researchNeed,
  },
  { name: "Hardware fit", lines: ["Hardware", "fit"], read: (scores) => scores.hardwareFit },
  {
    name: "Bachelor feasibility",
    lines: ["Bachelor", "feasibility"],
    read: (scores) => scores.feasibility,
  },
  {
    name: "Evidence strength",
    lines: ["Evidence", "strength"],
    read: (scores) => scores.evidenceStrength,
  },
  {
    name: "Publication potential",
    lines: ["Publication", "potential"],
    read: (scores) => scores.publicationPotential,
  },
  {
    name: "Prior-art headroom",
    lines: ["Prior-art", "headroom"],
    read: (scores) => 6 - scores.saturationRisk,
  },
  {
    name: "Hardware independence",
    lines: ["Hardware", "independence"],
    read: (scores) => 6 - scores.hardwareDependencyRisk,
  },
];

function polar(index: number, value: number, radius: number) {
  const angle = -Math.PI / 2 + (2 * Math.PI * index) / AXES.length;
  const scaled = (Math.max(0, Math.min(5, value)) / 5) * radius;
  return {
    x: 320 + scaled * Math.cos(angle),
    y: 320 + scaled * Math.sin(angle),
    angle,
  };
}

function points(values: number[], radius: number): string {
  return values
    .map((value, index) => {
      const point = polar(index, value, radius);
      return `${point.x},${point.y}`;
    })
    .join(" ");
}

export function RadarChart({ topics: ranked }: { topics: RankedTopic[] }) {
  const shown = ranked.slice(0, 5);
  return (
    <figure className="chart">
      <figcaption>
        <h3>Decision dimensions for the five highest-scoring topics</h3>
        <p>
          Source: editable 1–5 judgments. Prior-art headroom is 6 minus saturation risk.
          Hardware independence is 6 minus hardware-dependency risk. Those two axes are
          reversed only so a larger radius is more favorable. The decision-support score
          still subtracts the raw risks.
        </p>
      </figcaption>
      <svg viewBox="0 0 640 640" role="img" aria-label="Radar chart of the top five topics">
        <title>Decision dimensions for the five highest-scoring topics</title>
        {[1, 2, 3, 4, 5].map((ring) => (
          <polygon
            key={ring}
            points={points(Array(AXES.length).fill(ring), 190)}
            className="radar-ring"
          />
        ))}
        {AXES.map((axis, index) => {
          const end = polar(index, 5, 190);
          const label = polar(index, 5, 248);
          const anchor =
            Math.cos(label.angle) > 0.35 ? "start" : Math.cos(label.angle) < -0.35 ? "end" : "middle";
          return (
            <g key={axis.name}>
              <line x1={320} y1={320} x2={end.x} y2={end.y} className="radar-spoke" />
              <text x={label.x} y={label.y} textAnchor={anchor} className="chart-label">
                <tspan x={label.x} dy="-0.2em">
                  {axis.lines[0]}
                </tspan>
                <tspan x={label.x} dy="1.15em">
                  {axis.lines[1]}
                </tspan>
              </text>
            </g>
          );
        })}
        {shown.map((item, series) => {
          const values = AXES.map((axis) => axis.read(item.scores));
          return (
            <polygon
              key={item.topic.id}
              points={points(values, 190)}
              fill={SERIES[series]}
              fillOpacity={0.12}
              stroke={SERIES[series]}
              strokeWidth={2}
            />
          );
        })}
      </svg>
      <ul className="series-legend">
        {shown.map((item, series) => (
          <li key={item.topic.id}>
            <span className="swatch" style={{ background: SERIES[series] }} />
            <span>
              {item.topic.id}. {item.topic.title}
            </span>
          </li>
        ))}
      </ul>
      <div className="table-wrap chart-table">
        <table>
          <caption>Values plotted on the radar, including the two reversed risk axes.</caption>
          <thead>
            <tr>
              <th>Topic</th>
              {AXES.map((axis) => (
                <th key={axis.name}>{axis.name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((item) => (
              <tr key={item.topic.id}>
                <td>{item.topic.id}</td>
                {AXES.map((axis) => (
                  <td key={axis.name} className="num">
                    {axis.read(item.scores)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}

export function ScatterPlot({
  topics: ranked,
  onSelect,
}: {
  topics: RankedTopic[];
  onSelect: (id: string) => void;
}) {
  const width = 680;
  const height = 460;
  const pad = { left: 72, right: 64, top: 36, bottom: 64 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const xOf = (score: number) => pad.left + ((score - 1) / 4) * plotW;
  const yOf = (score: number) => pad.top + ((5 - score) / 4) * plotH;

  const groups = new Map<string, string[]>();
  for (const item of ranked) {
    const key = `${item.scores.feasibility}-${item.scores.researchNeed}`;
    groups.set(key, [...(groups.get(key) ?? []), item.topic.id]);
  }
  const jitter = new Map<string, number>();
  for (const ids of groups.values()) {
    ids.forEach((id, index) => {
      if (ids.length > 1) jitter.set(id, (index - (ids.length - 1) / 2) * 28);
    });
  }

  return (
    <figure className="chart">
      <figcaption>
        <h3>Thesis feasibility against research significance</h3>
        <p>
          X-axis: bachelor feasibility, editable score from 1 to 5. Y-axis: research
          significance, the research-need score from 1 to 5. Bubble area grows with novelty
          confidence. Color is prior-art saturation risk. Source: editable judgments, September
          2026 notes as the initial values. Points that share both scores are shifted sideways
          by a few pixels so the labels can be read. That shift is not data.
        </p>
      </figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Scatter plot of feasibility and research significance">
        <title>Thesis feasibility against research significance</title>
        {[1, 2, 3, 4, 5].map((tick) => (
          <g key={tick}>
            <line
              x1={xOf(tick)}
              y1={pad.top}
              x2={xOf(tick)}
              y2={pad.top + plotH}
              className="grid-line"
            />
            <line
              x1={pad.left}
              y1={yOf(tick)}
              x2={pad.left + plotW}
              y2={yOf(tick)}
              className="grid-line"
            />
            <text x={xOf(tick)} y={height - 28} textAnchor="middle" className="chart-label">
              {tick}
            </text>
            <text x={pad.left - 12} y={yOf(tick) + 4} textAnchor="end" className="chart-label">
              {tick}
            </text>
          </g>
        ))}
        <text x={pad.left + plotW / 2} y={height - 8} textAnchor="middle" className="axis-title">
          Bachelor feasibility (score, 1–5)
        </text>
        <text
          transform={`translate(18 ${pad.top + plotH / 2}) rotate(-90)`}
          textAnchor="middle"
          className="axis-title"
        >
          Research significance (score, 1–5)
        </text>
        {ranked.map((item) => {
          const radius = 8 + item.scores.novelty * 4;
          const cx = xOf(item.scores.feasibility) + (jitter.get(item.topic.id) ?? 0);
          const cy = yOf(item.scores.researchNeed);
          const color = SATURATION_COLOR[item.scores.saturationRisk - 1] ?? "#1e4d8c";
          return (
            <g
              key={item.topic.id}
              role="button"
              tabIndex={0}
              className="bubble"
              onClick={() => onSelect(item.topic.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onSelect(item.topic.id);
                }
              }}
            >
              <title>
                {`${item.topic.id}. ${item.topic.title}. Feasibility ${item.scores.feasibility}. Research significance ${item.scores.researchNeed}. Novelty confidence ${item.scores.novelty}. Saturation risk ${item.scores.saturationRisk}.`}
              </title>
              <circle cx={cx} cy={cy} r={radius} fill={color} fillOpacity={0.9} stroke="#ffffff" strokeWidth={1.5} />
              <text x={cx} y={cy + radius + 12} textAnchor="middle" className="point-label">
                {item.topic.id}
              </text>
            </g>
          );
        })}
      </svg>
      <ul className="series-legend">
        {SATURATION_COLOR.map((color, index) => (
          <li key={color}>
            <span className="swatch" style={{ background: color }} />
            <span>Saturation risk {index + 1}</span>
          </li>
        ))}
      </ul>
      <p className="fine">Bubble radius encodes novelty confidence from 1 (smallest) to 5 (largest).</p>
    </figure>
  );
}
