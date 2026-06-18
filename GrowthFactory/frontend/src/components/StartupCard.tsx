import { Link } from "react-router-dom";
import type { Criterion, Startup } from "../types";
import RatingBar from "./RatingBar";

interface Props {
  startup: Startup;
  criteria: Criterion[];
  saved?: boolean;
  onSave?: (id: number) => void;
  onUnsave?: (id: number) => void;
}

export default function StartupCard({
  startup,
  criteria,
  saved,
  onSave,
  onUnsave,
}: Props) {
  return (
    <div className="card">
      <Link to={`/startups/${startup.id}`} className="card__title">
        {startup.name}
      </Link>

      {startup.description && <p className="card__desc">{startup.description}</p>}

      <div className="card__ratings">
        {/* Overall sits at the top of the ratings list, same bar treatment. */}
        <RatingBar label="Overall" value={startup.overall_score} strong />
        {criteria.map((c) => (
          <RatingBar
            key={c.key}
            label={c.label}
            value={startup.scores?.[c.key]?.value ?? null}
          />
        ))}
      </div>

      <div className="card__foot">
        {startup.url && (
          <a
            className="card__site"
            href={startup.url}
            target="_blank"
            rel="noreferrer"
          >
            Site ↗
          </a>
        )}
        {saved ? (
          <button className="card__save" onClick={() => onUnsave?.(startup.id)}>
            Unsave
          </button>
        ) : (
          <button className="card__save" onClick={() => onSave?.(startup.id)}>
            Save
          </button>
        )}
      </div>
    </div>
  );
}
