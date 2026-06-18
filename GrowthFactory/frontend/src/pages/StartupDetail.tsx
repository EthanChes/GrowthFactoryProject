import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import RatingBar from "../components/RatingBar";
import type { GithubRepo, Startup } from "../types";

// Detail view: ratings (Overall first, then each criterion) as bars + rationale.
// GitHub repos and similar startups load automatically when the page opens.
// Contact info (scraped at ingest) is shown at the bottom.
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export default function StartupDetail() {
  const { id } = useParams();
  const startupId = Number(id);
  const [startup, setStartup] = useState<Startup | null>(null);
  const [repos, setRepos] = useState<GithubRepo[] | null>(null);
  const [similar, setSimilar] = useState<Startup[] | null>(null);

  useEffect(() => {
    api.getStartup(startupId).then(setStartup).catch(() => undefined);
    api.getRepos(startupId).then(setRepos).catch(() => setRepos([]));
    api.getSimilar(startupId).then(setSimilar).catch(() => setSimilar([]));
  }, [startupId]);

  if (!startup) return <p>Loading…</p>;

  const contact = startup.contact ?? { emails: [], links: {} };
  const hasContact =
    contact.emails.length > 0 || Object.keys(contact.links).length > 0;

  return (
    <article className="detail">
      <h2>{startup.name}</h2>
      {startup.url && (
        <a href={startup.url} target="_blank" rel="noreferrer">
          {startup.url}
        </a>
      )}
      {startup.description && <p>{startup.description}</p>}

      <section>
        <h3>Ratings</h3>
        <div className="ratings-detail">
          <div className="rating-detail">
            <RatingBar label="Overall" value={startup.overall_score} strong block />
          </div>
          {Object.values(startup.scores ?? {}).map((s) => (
            <div key={s.criterion} className="rating-detail">
              <RatingBar label={cap(s.criterion)} value={s.value} block />
              {s.rationale && <p className="rating-text">{s.rationale}</p>}
            </div>
          ))}
          {!startup.scores && <p className="empty">Not scored yet.</p>}
        </div>
      </section>

      <section>
        <h3>Related GitHub repos</h3>
        {repos === null ? (
          <p className="empty">Loading…</p>
        ) : repos.length === 0 ? (
          <p className="empty">No related repos found.</p>
        ) : (
          <ul>
            {repos.map((r) => (
              <li key={r.full_name}>
                <a href={r.html_url} target="_blank" rel="noreferrer">
                  {r.full_name}
                </a>{" "}
                ★{r.stars} {r.language && `· ${r.language}`}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h3>Similar startups</h3>
        {similar === null ? (
          <p className="empty">Loading…</p>
        ) : similar.length === 0 ? (
          <p className="empty">No similar startups yet.</p>
        ) : (
          <ul className="similar">
            {similar.map((s) => (
              <li key={s.id}>
                <Link to={`/startups/${s.id}`}>{s.name}</Link>
                <RatingBar value={s.overall_score} compact />
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="detail__contact">
        <h3>Contact</h3>
        {!hasContact ? (
          <p className="empty">No contact info found on the homepage.</p>
        ) : (
          <>
            {contact.emails.length > 0 && (
              <p>
                {contact.emails.map((e) => (
                  <a key={e} href={`mailto:${e}`}>
                    {e}
                  </a>
                ))}
              </p>
            )}
            {Object.keys(contact.links).length > 0 && (
              <p>
                {Object.entries(contact.links).map(([name, href]) => (
                  <a key={name} href={href} target="_blank" rel="noreferrer">
                    {name}
                  </a>
                ))}
              </p>
            )}
          </>
        )}
      </section>
    </article>
  );
}
