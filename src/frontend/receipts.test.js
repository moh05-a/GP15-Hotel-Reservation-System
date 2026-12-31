import test from "node:test";
import assert from "node:assert/strict";
import { pendingOperations, receipt } from "./src/receipts.js";

test("lost responses, retries and intentional duplicate entries", () => {
  const data = new Map();
  const storage = {
    getItem: (k) => data.get(k),
    setItem: (k, v) => data.set(k, v),
    removeItem: (k) => data.delete(k),
  };
  let n = 0;
  const open = () => pendingOperations(storage, "DEMO", 1, () => String(++n));
  const account = { folio: { lines: [] } };
  const first = open().start("charges");
  assert.equal(open().inspect(null, "charges").result, null);
  assert.equal(open().start("charges"), first);
  const line = { request_id: first, amount: 2500 };
  account.folio.lines.push(line);
  assert.equal(open().inspect(account, "charges").result, line);
  const second = open().start("charges");
  assert.notEqual(first, second);
  assert.equal(open().inspect(account, "charges").result, null);
  assert.equal(open().start("charges"), second);
});
test("payment receipts distinguish reversals and refunds from successful debits", () => {
  const a = {
    folio: {
      invoices: [{ request_id: "i", id: 3 }],
      refunds: [{ request_id: "r", status: "Pending" }],
    },
    payments: [
      { id: 1, attempt_id: "p", status: "Successful" },
      { original_id: 1, status: "Reversed" },
    ],
  };
  assert.equal(receipt(a, "payments", "p").payment, "Reversed");
  assert.equal(receipt(a, "refunds", "r").status, "Pending");
  assert.equal(receipt(a, "invoices", "i").id, 3);
});
