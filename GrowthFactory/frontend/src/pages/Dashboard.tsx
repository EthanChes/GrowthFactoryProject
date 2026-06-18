import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import SearchControls from "../components/SearchControls";
import StartupCard from "../components/StartupCard";
import type { Criterion, ListParams, Startup } from "../types";

const PAGE_SIZE = 12;

// Main dashboard: search/sort/filter the scored startup pool, loaded a page at a
// time ("Load more") rather than all at once — faster first paint and a tighter,
// less endless-feed layout.
export default function Dashboard() {
  const [criteria, setCriteria] = useState<Criterion[]>([]);
  const [startups, setStartups] = useState<Startup[]>([]);
  const [savedIds, setSavedIds] = useState<Set<number>>(new Set());
  const [params, setParams] = useState<ListParams>({ sort: "overall", order: "desc" });
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Bumped on each Shuffle click to force a fresh random fetch even when the
  // sort is already "random".
  const [shuffleNonce, setShuffleNonce] = useState(0);
  const offset = useRef(0);

  useEffect(() => {
    api.listCriteria().then(setCriteria).catch((e) => setError(String(e)));
    api
      .listSaved()
      .then((rows) => setSavedIds(new Set(rows.map((r) => r.id))))
      .catch(() => undefined);
  }, []);

  const fetchPage = useCallback(
    async (reset: boolean) => {
      setLoading(true);
      setError(null);
      try {
        const next = reset ? 0 : offset.current;
        const rows = await api.listStartups({ ...params, limit: PAGE_SIZE, offset: next });
        offset.current = next + rows.length;
        // No "load more" in shuffle mode — each page would reshuffle (dupes).
        // Click Shuffle again for a new random set instead.
        setHasMore(rows.length === PAGE_SIZE && params.sort !== "random");
        setStartups((prev) => (reset ? rows : [...prev, ...rows]));
      } catch (e) {
        setError(String(e));
      } finally {
        setLoading(false);
      }
    },
    [params, shuffleNonce]
  );

  // Refetch from the top whenever search/sort/filter changes.
  useEffect(() => {
    fetchPage(true);
  }, [fetchPage]);

  const shuffle = () => {
    setParams((p) => ({ ...p, sort: "random" }));
    setShuffleNonce((n) => n + 1);
  };

  const save = async (id: number) => {
    await api.save(id);
    setSavedIds((prev) => new Set(prev).add(id));
  };
  const unsave = async (id: number) => {
    await api.unsave(id);
    setSavedIds((prev) => {
      const next = new Set(prev);
      next.delete(id);
      return next;
    });
  };

  return (
    <div>
      <SearchControls
        criteria={criteria}
        params={params}
        onChange={setParams}
        onShuffle={shuffle}
      />
      {error && <p className="error">{error}</p>}
      <div className="grid">
        {startups.map((s) => (
          <StartupCard
            key={s.id}
            startup={s}
            criteria={criteria}
            saved={savedIds.has(s.id)}
            onSave={save}
            onUnsave={unsave}
          />
        ))}
      </div>
      {startups.length === 0 && !loading && !error && (
        <p className="empty">
          No startups yet. The fetcher ingests new launches every 24h.
        </p>
      )}
      <div className="loadmore">
        {hasMore && (
          <button onClick={() => fetchPage(false)} disabled={loading}>
            {loading ? "Loading…" : "Load more"}
          </button>
        )}
        {loading && startups.length === 0 && <p className="empty">Loading…</p>}
      </div>
    </div>
  );
}
