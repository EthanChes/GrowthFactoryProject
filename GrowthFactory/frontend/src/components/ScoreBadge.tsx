// Colored 0-100 score pill. Green = strong, red = weak. Used for both the
// overall score and individual criterion scores (higher is always better).

interface Props {
  value: number | null;
  label?: string;
}

function color(value: number): string {
  if (value >= 75) return "#1a7f37"; // green
  if (value >= 50) return "#9a6700"; // amber
  return "#cf222e"; // red
}

export default function ScoreBadge({ value, label }: Props) {
  if (value === null || value === undefined) {
    return <span className="badge badge--empty">{label ? `${label}: —` : "—"}</span>;
  }
  return (
    <span className="badge" style={{ background: color(value) }}>
      {label ? `${label} ` : ""}
      {Math.round(value)}
    </span>
  );
}
