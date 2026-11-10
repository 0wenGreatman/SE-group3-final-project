// Pending operations overlap safely; confirmed reads remain monotonic per identity.
export function createReadTracker() {
  let userId, generation = 0;
  const pending = new Map(), confirmed = new Set();
  return {
    identity(next) {
      if (next !== userId) { userId = next; generation++; pending.clear(); confirmed.clear(); }
    },
    begin(rows, id) {
      const epoch = generation, operation = Symbol();
      const ids = rows.filter((n) => n.userId === userId && (!id || n.id === id)).map((n) => n.id);
      pending.set(operation, new Set(ids));
      return (success) => {
        if (epoch !== generation || !pending.has(operation)) return false;
        pending.delete(operation);
        if (success) ids.forEach((key) => confirmed.add(key));
        return true;
      };
    },
    project(rows) {
      const active = new Set([...confirmed, ...[...pending.values()].flatMap((ids) => [...ids])]);
      return rows.filter((n) => n.userId === userId).map((n) => n.readAt || !active.has(n.id) ? n : { ...n, readAt: Date.now() });
    },
  };
}
