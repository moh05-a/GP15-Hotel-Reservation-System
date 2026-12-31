import React, { useEffect, useState } from "react";
import { api, fields, key } from "./api";
import { Feedback } from "./Feedback";
import { pendingOperations } from "./receipts";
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
const actions = ["charges", "payments", "refunds", "invoices"];
const book = (a) =>
  pendingOperations(sessionStorage, a.reference, a.folio.id, key);

function outcome(action, result) {
  if (action === "payments") {
    switch (result.payment) {
      case "Failed":
        return ["error", "Payment declined. Try again."];
      case "Reversed":
        return [
          "warning",
          "Payment reversed. Check the balance before retrying.",
        ];
      case "NeedsReconciliation":
        return [
          "warning",
          "Uncertain payment. Check Needs review before retrying.",
        ];
      default:
        return ["success", "Payment recorded successfully."];
    }
  }
  if (action === "refunds")
    return unsettled(result)
      ? ["warning", "Refund pending · " + jod(result.amount)]
      : [
          "success",
          result.amount ? "Refunded · " + jod(result.amount) : "No refund due.",
        ];
  return [
    "success",
    action === "charges" ? "Bill updated. Line recorded." : "Invoice issued.",
  ];
}

function Message({ note, area }) {
  return note?.area === area ? (
    <Feedback tone={note.tone}>{note.text}</Feedback>
  ) : null;
}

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
    <div className="totals">
      <Row label="Subtotal" value={jod(bill.subtotal)} />
      <Row label={`Tax ${bill.tax_percent}%`} value={jod(bill.tax)} />
      <Row label="Grand total" value={jod(bill.total)} />
      <Row label="Net payments received" value={jod(bill.paid)} />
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
        `${x.date} · ${x.kind} · ${x.description}` +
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

function Account({ account, act, openInvoice, note }) {
  const { folio, payments } = account;
  const waiting = folio?.refunds.find(unsettled);
  const reviewing = payments.some((p) => p.status === "NeedsReconciliation");
  return (
    <div className="stack">
      <div className="card stack">
        <h2>{account.guest}</h2>
        <a
          className="back"
          href={
            account.stay_id ? "#front-desk/" + account.stay_id : "#front-desk"
          }
        >
          ← Back to front desk
        </a>
        <Message note={note} area="top" />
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
        <Message note={note} area="payments" />
        {reviewing && note?.area !== "payments" && (
          <Feedback tone="warning">
            Check the unresolved payment in Needs review.
          </Feedback>
        )}
        {folio?.balance > 0 && !reviewing && (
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
          <Feedback tone="warning">
            Refund pending · {jod(waiting.amount)}. Do not return this money
            again.
          </Feedback>
        )}
        <Message note={note} area="refunds" />
        {folio?.balance < 0 && !waiting && !reviewing && (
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
          <Message note={note} area="charges" />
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
        <form className="card stack" onSubmit={act("invoices", "request_id")}>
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

export default function Billing({ run, param }) {
  const [review, setReview] = useState("");
  const [list, setList] = useState(null),
    [account, setAccount] = useState(null),
    [invoice, setInvoice] = useState(null),
    [note, setNote] = useState("");
  const refresh = async () => setList(await api("billing"));
  useEffect(() => {
    run(async () => {
      await refresh();
      if (param) await open(param);
    });
  }, []);
  const load = (reference) =>
    api("billing/bookings/" + encodeURIComponent(reference));
  function notify(area, [tone, text]) {
    setNote({ area, tone, text });
  }
  async function open(reference) {
    setInvoice(null);
    setNote(null);
    setAccount(null);
    const current = await load(reference);
    setAccount(current);
    if (current.folio) {
      for (const action of actions) {
        const prior = book(current).inspect(current, action);
        if (prior)
          notify(
            "top",
            prior.result
              ? outcome(action, prior.result)
              : [
                  "warning",
                  "Unresolved " +
                    action +
                    " request. Retry the original entry before adding another.",
                ],
          );
      }
    }
    return current;
  }

  const act = (action, name, extra) => (e) => {
    e.preventDefault();
    const data = { ...fields(e), ...extra };
    if (data.quantity) data.quantity = Number(data.quantity);
    if (
      action === "refunds" &&
      !confirm("Refund " + jod(data.expected_amount) + " to this guest?")
    )
      return;
    run(async () => {
      setNote(null);
      setReview("");
      const pending = book(account);
      if (pending.has(action)) {
        // Recheck before sending anything if the last response AND the reload failed.
        const latest = await load(account.reference);
        setAccount(latest);
        const prior = pending.inspect(latest, action);
        if (prior?.result) {
          const [tone, text] = outcome(action, prior.result);
          notify("top", [
            tone,
            "Earlier request found. " + text + " No new request sent.",
          ]);
          await refresh();
          return;
        }
        if (
          !confirm("The prior entry is still missing. Retry that same request?")
        )
          return;
      }
      const id = pending.start(action);
      let result, problem;
      try {
        result = await api(
          "billing/folios/" + account.folio.id + "/" + action,
          { ...data, [name]: id },
        );
        pending.finish(action);
      } catch (e) {
        problem = e;
      }
      const current = await load(account.reference).catch(() => null);
      if (current) setAccount(current);
      await refresh().catch(() => {});
      if (problem) {
        const saved = pending.inspect(current, action)?.result;
        if (saved) result = saved;
        else {
          if ([400, 404, 409, 422].includes(problem.status)) {
            pending.finish(action);
            notify(action === "invoices" ? "top" : action, [
              "error",
              problem.message,
            ]);
          } else
            notify("top", [
              "warning",
              "Outcome unknown. Check this bill and retry only the original entry.",
            ]);
          return;
        }
      }
      if (action === "invoices") {
        setInvoice(
          result.lines ? result : await api("billing/invoices/" + result.id),
        );
        return;
      }
      if (!current) {
        notify("top", [
          "warning",
          "Request recorded. Reopen the bill to check the result before continuing.",
        ]);
        return;
      }
      if (action === "refunds")
        result = current.folio.refunds.find((x) => x.request_id === id);
      notify(action, outcome(action, result));
    });
  };
  function resolve(p, settled) {
    if (!confirm("Record this verified transaction outcome?")) return;
    run(async () => {
      const result = await api(`billing/payments/${p.id}/resolve`, { settled });
      if (p.reference) await open(p.reference);
      await refresh();
      setReview(
        p.guest +
          " · " +
          p.kind +
          " · " +
          result.status +
          ". " +
          (settled ? "Settlement recorded." : "Marked as not received."),
      );
    });
  }
  return (
    <section className="stack">
      <small>Reception · Bills and simulated payments</small>
      <h1>Billing</h1>
      {!list && <p>Loading accounts…</p>}
      <Feedback>{review}</Feedback>
      <div className="grid split">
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
              <p>
                Check what happened to each payment, then record the result.
              </p>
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
            <div className="choices">
              {list?.accounts.map((a) => (
                <button
                  key={a.reference}
                  className="alt"
                  onClick={() => run(() => open(a.reference))}
                >
                  <b>
                    Room {a.room} · {a.guest}
                  </b>
                  <span>
                    {a.reference} ·{" "}
                    {a.balance > 0
                      ? jod(a.balance) + " due"
                      : a.balance < 0
                        ? jod(-a.balance) + " to refund"
                        : "Settled"}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
        <div
          className="detail"
          key={invoice?.id || account?.reference}
          ref={(el) => {
            if (el && (invoice || account) && !el.dataset.open) {
              el.dataset.open = "1";
              el.scrollIntoView({ block: "nearest" });
            }
          }}
        >
          {invoice ? (
            <InvoiceCard invoice={invoice} close={() => setInvoice(null)} />
          ) : account ? (
            <Account
              note={note}
              account={account}
              act={act}
              openInvoice={(id) =>
                run(async () => setInvoice(await api("billing/invoices/" + id)))
              }
            />
          ) : (
            <div className="card">
              <h2>Bill details</h2>
              <p>Choose a bill or enter a booking reference.</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
