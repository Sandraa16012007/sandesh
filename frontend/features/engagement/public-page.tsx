"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/features/users/components/inline-alert";

type View = "home" | "feedback" | "unsubscribe" | "redirect";
type Action = "feedback" | "participate" | "unsubscribe";
type LinkStatus = {
  has_destination: boolean;
  feedback_submitted: boolean;
  participation_confirmed: boolean;
  unsubscribe_processed: boolean;
  unsubscribed: boolean;
};
type ActionResult = { recorded: boolean; destination: string | null };

const headings: Record<View, string> = {
  home: "Campaign response", feedback: "Feedback and participation",
  unsubscribe: "Unsubscribe from campaign messages", redirect: "Opening campaign information",
};
const unavailable = "This link is invalid, expired, or revoked. Open the original campaign message to try again.";
const results: Record<Action, string> = {
  feedback: "Feedback saved.",
  participate: "Participation recorded.",
  unsubscribe: "You have unsubscribed.",
};
const linkStyle = "inline-flex min-h-11 items-center font-semibold text-[#5B3FBD] underline underline-offset-4";

async function post<T>(action: Action | "status" | "visit", token: string, values: object = {}): Promise<T> {
  const response = await fetch(`/api/v1/public/engagement/${action}`, {
    method: "POST", credentials: "omit", cache: "no-store",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, ...values }),
  });
  if (!response.ok) {
    throw new Error(response.status === 404 ? unavailable : response.status === 429
      ? "Too many requests. Wait a minute and try again."
      : "The request could not be completed. Try again.");
  }
  return response.json();
}

export function EngagementPage({ view }: { view: View }) {
  const current = useRef<{ token: string; request: Promise<LinkStatus | string> } | null>(null);
  const retainedToken = useRef("");
  const pending = useRef(false);
  const [session, setSession] = useState<{ token: string; status: LinkStatus }>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;
    function open() {
      const fragment = window.location.hash.slice(1);
      const token = fragment || retainedToken.current;
      retainedToken.current = token;
      if (fragment) window.history.replaceState(window.history.state, "", window.location.pathname);
      if (!current.current || current.current.token !== token) {
        const request = async () => {
          if (!/^[A-Za-z0-9_-]{24}$/.test(token)) throw new Error(unavailable);
          if (view === "home" || view === "redirect") {
            const result = await post<ActionResult>("visit", token);
            if (view === "redirect" && result.destination) return result.destination;
          }
          return post<LinkStatus>("status", token);
        };
        current.current = { token, request: request() };
      }
      const opening = current.current;
      void opening.request.then(result => {
        if (!active || opening !== current.current) return;
        if (typeof result === "string") {
          window.location.replace(result);
          return;
        }
        setError("");
        setSession({ token, status: result });
      }).catch((reason: unknown) => {
        if (active && opening === current.current) {
          setSession(undefined);
          setError(reason instanceof TypeError ? "Could not connect. Try again."
            : reason instanceof Error ? reason.message : unavailable);
        }
      });
    }
    function changeLink() {
      setSession(undefined);
      setError("");
      setNotice("");
      open();
    }
    open();
    window.addEventListener("hashchange", changeLink);
    return () => { active = false; window.removeEventListener("hashchange", changeLink); };
  }, [view, revision]);

  async function act(action: Action, values: object) {
    if (!session || pending.current) return;
    pending.current = true;
    const { token } = session;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await post<ActionResult>(action, token, values);
      const status = { ...session.status };
      if (action === "feedback") status.feedback_submitted = true;
      if (action === "participate") status.participation_confirmed = true;
      if (action === "unsubscribe") {
        if (result.recorded) {
          status.unsubscribed = true;
          status.unsubscribe_processed = true;
        } else {
          Object.assign(status, await post<LinkStatus>("status", token));
        }
      }
      if (token === current.current?.token) {
        setSession({ token, status });
        if (result.recorded) setNotice(results[action]);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The request could not be completed.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  function feedback(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void act("feedback", { rating: Number(fields.get("rating")), comment: fields.get("comment") });
  }

  const href = (path = "/engage") => `${path}#${session?.token ?? ""}`;
  const status = session?.status;
  return <main className="mx-auto w-full max-w-lg px-4 py-8 sm:py-14">
    <div className="space-y-5 rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs sm:p-8">
      <h1 className="text-2xl font-semibold text-[#0F1222]">{headings[view]}</h1>
      {error && <InlineAlert tone="error">{error}</InlineAlert>}
      {notice && <InlineAlert tone="success">{notice}</InlineAlert>}
      {!status && !error && <p role="status">Checking campaign link…</p>}
      {!status && error !== unavailable && error && <Button type="button" onClick={() => {
        current.current = null;
        setError("");
        setRevision(value => value + 1);
      }}>Try again</Button>}
      {status && view === "home" && <nav aria-label="Campaign response actions" className="grid gap-2">
        {status.has_destination && <a className={linkStyle} href={href("/engage/redirect")}>Open campaign information</a>}
        <a className={linkStyle} href={href("/engage/feedback")}>Leave feedback or participate</a>
        <a className={linkStyle} href={href("/engage/unsubscribe")}>Unsubscribe</a>
      </nav>}
      {status && view === "redirect" && <InlineAlert>This message has no onward destination.</InlineAlert>}
      {status && view === "feedback" && <>
        {status.feedback_submitted ? notice !== results.feedback && <p>Feedback was already submitted for this message.</p> :
          <form className="space-y-4" onSubmit={feedback}>
            <label className="block font-medium">Rating
              <select name="rating" required defaultValue="" className="mt-1 block min-h-11 w-full rounded-lg border border-[#E3E1F1] bg-white px-3">
                <option value="" disabled>Choose a rating</option>
                {[1, 2, 3, 4, 5].map(value => <option key={value} value={value}>{value} out of 5</option>)}
              </select>
            </label>
            <label className="block font-medium">Comment (optional)
              <textarea name="comment" maxLength={1000} rows={4} className="mt-1 block w-full rounded-lg border border-[#E3E1F1] p-3" />
            </label>
            <Button type="submit" className="min-h-11 w-full sm:w-auto" disabled={busy}>Submit feedback</Button>
          </form>}
        <section className="space-y-3 border-t border-[#E3E1F1] pt-5" aria-labelledby="participation-heading">
          <h2 id="participation-heading" className="font-semibold">Participation</h2>
          {status.participation_confirmed ? notice !== results.participate && <p>Participation was already confirmed for this message.</p>
            : <Button type="button" className="min-h-11 w-full sm:w-auto" variant="outline" disabled={busy}
              onClick={() => void act("participate", { confirm: true })}>Confirm participation</Button>}
        </section>
      </>}
      {status && view === "unsubscribe" && (status.unsubscribed || status.unsubscribe_processed
        ? notice !== results.unsubscribe && <p>{status.unsubscribed ? "You are already unsubscribed." : "This unsubscribe request was already handled."}</p>
        : <>
          <p>Confirm that you want to stop receiving campaign messages.</p>
          <Button type="button" className="min-h-11 w-full sm:w-auto" variant="danger" disabled={busy}
            onClick={() => void act("unsubscribe", { confirm: true })}>Confirm unsubscribe</Button>
        </>)}
      {status && view !== "home" && <a className={linkStyle} href={href()}>Back to campaign response</a>}
    </div>
  </main>;
}
