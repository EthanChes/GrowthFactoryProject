// A rating bar. Length AND color encode the 0-100 value via a continuous
// red -> yellow -> green hue (low = red, high = green).
//
// Layouts:
//   default  — gray label on the left, left-anchored bar on the right (cards)
//   block    — label centered on top; the bar grows OUTWARD FROM THE CENTER,
//              so a low score is short + red and a high score is long + green
//              (detail page)
//   compact  — bar only, fixed width (inline lists)

interface Props {
  label?: string;
  value: number | null;
  strong?: boolean; // emphasize the label (Overall row)
  compact?: boolean;
  block?: boolean;
}

// 0 -> red (hue 0), 50 -> yellow (hue 60), 100 -> green (hue 120).
function color(v: number): string {
  return `hsl(${Math.round(v * 1.2)}, 80%, 45%)`;
}

export default function RatingBar({ label, value, strong, compact, block }: Props) {
  const pct = value === null ? 0 : Math.max(0, Math.min(100, value));
  const cls =
    "rating" + (compact ? " rating--compact" : "") + (block ? " rating--block" : "");
  return (
    <div className={cls}>
      {!compact && (
        <span className={`rating__label${strong ? " rating__label--strong" : ""}`}>
          {label}
        </span>
      )}
      <div className={`rating__track${block ? " rating__track--center" : ""}`}>
        {value !== null && (
          <div
            className={`rating__fill${block ? " rating__fill--center" : ""}`}
            style={{ width: `${pct}%`, background: color(pct) }}
          />
        )}
      </div>
    </div>
  );
}
