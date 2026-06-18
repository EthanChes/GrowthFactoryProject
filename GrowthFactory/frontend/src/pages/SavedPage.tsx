import { useEffect, useState } from "react";
import { api } from "../api/client";
import StartupCard from "../components/StartupCard";
import type { Criterion, Startup } from "../types";

export default function SavedPage() {
  const [criteria, setCriteria] = useState<Criterion[]>([]);
  const [saved, setSaved] = useState<Startup[]>([]);

  const load = () => api.listSaved().then(setSaved).catch(() => undefined);

  useEffect(() => {
    api.listCriteria().then(setCriteria).catch(() => undefined);
    load();
  }, []);

  const unsave = async (id: number) => {
    await api.unsave(id);
    setSaved((prev) => prev.filter((s) => s.id !== id));
  };

  return (
    <div>
      <h2>Saved startups</h2>
      <div className="grid">
        {saved.map((s) => (
          <StartupCard
            key={s.id}
            startup={s}
            criteria={criteria}
            saved
            onUnsave={unsave}
          />
        ))}
        {saved.length === 0 && <p className="empty">Nothing saved yet.</p>}
      </div>
    </div>
  );
}
