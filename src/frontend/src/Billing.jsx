import React, { useEffect, useState } from "react";
import { api, fields, key } from "./api";
import { jod, when } from "./money";

const STATUS = { NeedsReconciliation: "Needs review" };
const DIRECTION = {
  Booking: "Money in · Booking payment",
  Additional: "Money in · Additional payment",
  Refund: "Money out · Refund to guest",
  Reversal: "Money out · Returned payment",
};
const unsettled = (x) =>
  x.status === "Pending" || x.status === "NeedsReconciliation";
// Request IDs without a clear answer yet. The next try sends the same ID, so it
// cannot be recorded twice, even after another bill or screen was opened.
const unanswered = new Map();

function Row({ label, value }) {
  return (
    <div className="line">
      <span>{label}</span>
      <span>{value}</span>
    </div>
  );
}

function Totals({ bill }) {
  return (
    <div>
      <Row label="Subtotal" value={jod(bill.subtotal)} />
      <Row label={`Tax ${bill.tax_percent}%`} value={jod(bill.tax)} />
      <Row label="Total" value={jod(bill.total)} />
      <Row label="Paid" value={jod(bill.paid)} />
      <b>
        <Row
          label={bill.balance < 0 ? "To refund" : "Balance due"}
          value={jod(Math.abs(bill.balance))}
        />
      </b>
    </div>
  );
}

function Lines({ lines }) {
  return lines.map((x, i) => (
    <Row
      key={i}
      label={
        `${x.date} · ${x.kind === "Credit" ? "Credit: " : ""}${x.description}` +
        (x.quantity > 1 ? ` · ${x.quantity} × ${jod(x.unit_price)}` : "")
      }
      value={jod(x.amount)}
    />
  ));
}

function InvoiceCard({ invoice, close }) {
  return (
    <article className="card stack invoice">
      <small>Dara Hotel · Amman</small>
      <h2>Invoice {invoice.number}</h2>
      <p>
        {invoice.guest} · Room {invoice.room}
        <br />
        Booking {invoice.reference} · {invoice.arrival} to {invoice.departure}
        <br />
        Issued {when(invoice.issued_at)}
      </p>
      <Lines lines={invoice.lines} />
      <Totals bill={invoice} />
      {invoice.balance_now !== invoice.balance && (
        <p>Balance now, after later payments: {jod(invoice.balance_now)}</p>
      )}
      <p>Training invoice. All payments are simulated.</p>
      <div className="actions">
        <button onClick={() => window.print()}>Print</button>
        <button className="alt" onClick={close}>
          Back to bill
        </button>
      </div>
    </article>
  );
}

function Account({ account, act, openInvoice }) {
  const { folio, payments } = account;
  const waiting = folio?.refunds.find(unsettled);
  return (
    <div className="stack">
      <div className="card stack">
        <h2>{account.guest}</h2>
        <p>
          <b>{account.reference}</b> · {account.status}
          {account.room && ` · Room ${account.room}`}
          <br />
          {account.arrival} to {account.departure}
        </p>
        {folio ? (
          <>
            <h3>Folio · {folio.status}</h3>
            <Lines lines={folio.lines} />
            <Totals bill={folio} />
          </>
        ) : (
          <p role="status">
            The folio opens at check-in. Paid so far: {jod(account.paid)}.
          </p>
        )}
      </div>
      <div className="card stack">
        <h3>Payments (simulated)</h3>
        {payments.length === 0 && <p>No payments.</p>}
        {payments.map((p) => (
          <Row
            key={p.id}
            label={`${when(p.at)} · ${p.kind} · ${STATUS[p.status] || p.status}`}
            value={jod(p.amount)}
          />
        ))}
        {folio?.balance > 0 && (
          <form
            key={"pay" + folio.balance}
            className="stack"
            onSubmit={act("payments", "attempt_id")}
          >
            <label>
              Amount in JOD
              <input
                name="amount"
                required
                inputMode="decimal"
                pattern="[0-9]{1,6}(\.[0-9]{1,3})?"
                defaultValue={(folio.balance / 1000).toFixed(3)}
              />
            </label>
            <label>
              Simulated result
              <select name="mode">
                <option value="approve">Approved</option>
                <option value="decline">Declined</option>
                <option value="uncertain">No clear answer</option>
              </select>
            </label>
            <button>Record payment</button>
          </form>
        )}
        {waiting && (
          <p>
            Refund pending: {jod(waiting.amount)}. Do not return this money again.
          </p>
        )}
        {folio?.balance < 0 && !waiting && (
          <form
            className="stack"
            onSubmit={act("refunds", "request_id", {
              expected_amount: -folio.balance,
            })}
          >
            <label>
              Reason
              <input name="reason" required minLength={3} maxLength={200} />
            </label>
            <button>Refund {jod(-folio.balance)}</button>
          </form>
        )}
      </div>
      {folio?.status === "Open" && (
        <form
          key={"charge" + folio.lines.length}
          className="card stack"
          onSubmit={act("charges", "request_id")}
        >
          <h3>Add to the bill</h3>
          <label>
            Type
            <select name="kind">
              <option value="Extra">Extra charge</option>
              <option value="Credit">Credit (lowers the bill)</option>
            </select>
          </label>
          <label>
            Description
            <input name="description" required minLength={2} maxLength={120} />
          </label>
          <label>
            Quantity
            <input
              name="quantity"
              type="number"
              min="1"
              max="1000"
              defaultValue="1"
              required
            />
          </label>
          <label>
            Unit price in JOD
            <input
              name="unit_price"
              required
              inputMode="decimal"
              pattern="[0-9]{1,6}(\.[0-9]{1,3})?"
            />
          </label>
          <button>Add line</button>
        </form>
      )}
      {folio && (
        <form
          className="card stack"
          onSubmit={act("invoices", "request_id")}
        >
          <h3>Invoices</h3>
          {folio.invoices.map((i) => (
            <button
              key={i.id}
              type="button"
              className="alt"
              onClick={() => openInvoice(i.id)}
            >
              {i.number} · {jod(i.total)}
            </button>
          ))}
          <button>Issue invoice</button>
        </form>
      )}
    </div>
  );
}

export default function Billing({ run }) {
  const [list, setList] = useState(null),
    [account, setAccount] = useState(null),
    [invoice, setInvoice] = useState(null),
    [note, setNote] = useState("");
  const refresh = async () => setList(await api("billing"));
  useEffect(() => {
    run(refresh);
  }, []);
  const load = (reference) =>
    api("billing/bookings/" + encodeURIComponent(reference));
  async function open(reference) {
    setInvoice(null);
    setNote("");
    setAccount(null);
    const current = await load(reference);
    setAccount(current);
    return current;
  }
  // Nothing is sent again without the receptionist. First show the current bill.
  async function send(action, name, data) {
    const slot = `${account.folio.id}/${action}`;
    const id = unanswered.get(slot) || key();
    unanswered.set(slot, id);
    try {
      const path = `billing/folios/${account.folio.id}/${action}`;
      const result = await api(path, { ...data, [name]: id });
      unanswered.delete(slot);
      return { result, id };
    } catch (problem) {
      const refused = problem.status < 500;
      if (refused) unanswered.delete(slot);
      const current = await load(account.reference).catch(() => null);
      if (current) setAccount(current);
      await refresh().catch(() => {});
      if (refused) throw problem;
      if (current?.folio?.refunds.some((x) => x.request_id === id)) {
        // The refund was saved, so its state is known and it is not sent again.
        unanswered.delete(slot);
        return { result: {}, id };
      }
      throw new Error(
        current
          ? "No clear answer. The bill below is up to date. Try again only if your entry is missing."
          : "No clear answer. Find the bill again and check it before you try again.",
      );
    }
  }
  const act = (action, name, extra) => (e) => {
    e.preventDefault();
    const data = { ...fields(e), ...extra };
    if (data.quantity) data.quantity = Number(data.quantity);
    run(async () => {
      setNote("");
      const { result, id } = await send(action, name, data);
      let current;
      try {
        current = await open(account.reference);
        await refresh();
      } catch {
        throw new Error("Saved, but the bill did not reload. Find it again.");
      }
      if (action === "invoices") setInvoice(result);
      if (result.payment === "Failed") setNote("Payment declined. Try again.");
      if (result.payment === "Reversed")
        setNote("That payment was reversed. Record it again.");
      if (result.payment === "NeedsReconciliation")
        setNote("No clear answer. Check the payment under “Needs review”.");
      if (action === "refunds") {
        const saved = current.folio.refunds.find((x) => x.request_id === id);
        const word = unsettled(saved) ? "Refund pending:" : "Refunded";
        setNote(`${word} ${jod(saved.amount)}.`);
      }
    });
  };
  function resolve(p, settled) {
    run(async () => {
      await api(`billing/payments/${p.id}/resolve`, { settled });
      if (account) await open(account.reference);
      await refresh();
    });
  }
  return (
    <section className="stack">
      <small>Reception · Bills and simulated payments</small>
      <h1>Billing</h1>
      {note && <p role="status">{note}</p>}
      <div className="grid">
        <div className="stack screen">
          <form
            className="card stack"
            onSubmit={(e) => {
              e.preventDefault();
              const { reference } = fields(e);
              run(() => open(reference));
            }}
          >
            <label>
              Booking reference
              <input name="reference" required maxLength={40} />
            </label>
            <button>Find bill</button>
          </form>
          {list?.review.length > 0 && (
            <div className="card stack">
              <h2>Needs review</h2>
              <p>Check what happened to each payment, then record the result.</p>
              {list.review.map((p) => (
                <div key={p.id} className="stack">
                  <Row
                    label={`${p.guest} · ${p.reference || "No booking"}`}
                    value={jod(p.amount)}
                  />
                  <small>{DIRECTION[p.kind]}</small>
                  {p.original_id ? (
                    <div className="actions">
                      <button className="alt" onClick={() => resolve(p, true)}>
                        Money returned to guest
                      </button>
                      <span>If not returned yet, leave it here.</span>
                    </div>
                  ) : (
                    <div className="actions">
                      <button className="alt" onClick={() => resolve(p, true)}>
                        Money received
                      </button>
                      <button className="alt" onClick={() => resolve(p, false)}>
                        Not received
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
          <div className="card stack">
            <h2>Bills</h2>
            {list?.accounts.length === 0 && <p>No bills yet.</p>}
            {list?.accounts.map((a) => (
              <button
                key={a.reference}
                className="alt"
                onClick={() => run(() => open(a.reference))}
              >
                Room {a.room} · {a.guest} ·{" "}
                {a.balance > 0
                  ? jod(a.balance) + " due"
                  : a.balance < 0
                    ? jod(-a.balance) + " to refund"
                    : "Settled"}
              </button>
            ))}
          </div>
        </div>
        {invoice ? (
          <InvoiceCard invoice={invoice} close={() => setInvoice(null)} />
        ) : account ? (
          <Account
            account={account}
            act={act}
            openInvoice={(id) =>
              run(async () => setInvoice(await api("billing/invoices/" + id)))
            }
          />
        ) : (
          <div className="card">
            <h2>Start here</h2>
            <p>Choose a bill or enter a booking reference.</p>
          </div>
        )}
      </div>
    </section>
  );
}
