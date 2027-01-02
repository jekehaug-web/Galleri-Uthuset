import { HISTORY_ACTION_LABELS, historyChangeLines } from "@/lib/history";

type HistoryEvent = {
  id: string;
  action: string;
  changes: unknown;
  createdAt: Date;
  user: { name: string | null; email: string } | null;
};

export function HistoryTimeline({ events }: { events: HistoryEvent[] }) {
  if (!events.length) {
    return <p className="muted mt-2">Ingen hendelser ennå.</p>;
  }

  return (
    <ol className="mt-3 flex flex-col gap-3 border-l border-[var(--line)] pl-4">
      {events.map((event) => {
        const lines = historyChangeLines(event.changes);
        return (
          <li key={event.id} className="relative">
            <span className="absolute -left-[1.35rem] top-1.5 h-2.5 w-2.5 rounded-full bg-[var(--accent)]" />
            <p className="font-medium">{HISTORY_ACTION_LABELS[event.action] ?? event.action}</p>
            <p className="muted text-sm">
              {event.createdAt.toISOString().slice(0, 16).replace("T", " ")} ·{" "}
              {event.user?.name || event.user?.email || "ukjent"}
            </p>
            {lines.length ? (
              <ul className="mt-1 text-sm">
                {lines.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
