// Match the server's receipt for this exact operation, never just its amount or text.
export function receipt(account, action, id) {
  const f = account?.folio;
  if (!f) return null;
  switch (action) {
    case "charges":
      return f.lines.find((x) => x.request_id === id);
    case "refunds":
      return f.refunds.find((x) => x.request_id === id);
    case "invoices":
      return f.invoices.find((x) => x.request_id === id);
    case "payments": {
      const p = account.payments.find((x) => x.attempt_id === id);
      if (!p) return null;
      const reversed = account.payments.some(
        (x) => x.original_id === p.id && x.status === "Reversed",
      );
      return { payment: reversed ? "Reversed" : p.status };
    }
  }
}

// The tab retains only an opaque request ID, never the form or guest details.
// A failed read cannot clear an unknown outcome.
export function pendingOperations(storage, reference, folio, makeId) {
  const prefix = "dara:pending:" + reference + ":" + folio + ":";
  return {
    has(action) {
      return !!storage.getItem(prefix + action);
    },
    start(action) {
      const slot = prefix + action;
      const id = storage.getItem(slot) || makeId();
      storage.setItem(slot, id);
      return id;
    },
    finish(action) {
      storage.removeItem(prefix + action);
    },
    inspect(account, action) {
      const id = storage.getItem(prefix + action);
      if (!id) return null;
      const result = receipt(account, action, id) ?? null;
      if (result) this.finish(action);
      return { id, result };
    },
  };
}
