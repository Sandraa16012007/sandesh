"use client";

import React, { useCallback, useRef, useState } from "react";
import { getReadiness, testProvider } from "@/api/distribution";
import { Can } from "@/components/auth";
import { Button } from "@/components/ui/button";
import { ConfirmActionDialog } from "@/features/users/components/confirm-action-dialog";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { parseApiError } from "@/lib/api-error";
import { DISTRIBUTION_CHANNELS, type DistributionChannel, type ProbeResult, type Readiness } from "@/types/distribution";
import { useDistributionResource } from "../hooks/useDistributionResource";
import { CHANNEL_LABEL, DistributionPanel, ProviderBadge, controlClass, labelClass, providerName, reasonName } from "./distribution-display";

export function CampaignIntegrationsTab({ campaignId }: { campaignId: number }) {
  const load = useCallback((signal: AbortSignal) => getReadiness(campaignId, signal), [campaignId]);
  const readiness = useDistributionResource(`providers:${campaignId}`, load);

  return <div className="space-y-5">
    <DistributionPanel title="Campaign provider configuration" action={<Button type="button" variant="outline" size="sm" onClick={readiness.refresh}>Refresh readiness</Button>}>
      {readiness.error && <InlineAlert tone="error" title="Could not load provider configuration">{readiness.error.message}</InlineAlert>}
      {readiness.loading && <p role="status" className="text-sm text-[#5B607A]">Loading provider configuration…</p>}
      {readiness.data && <div className="grid gap-3 sm:grid-cols-2">
        {DISTRIBUTION_CHANNELS.map(channel => {
          const provider = readiness.data![channel];
          if (!provider) return null;
          return <div key={channel} className="space-y-3 rounded-lg border border-[#E3E1F1] bg-[#F9F8FD] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-semibold">{CHANNEL_LABEL[channel]}</h3><ProviderBadge readiness={provider} channel={channel} /></div>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-2"><dt className="text-[#5B607A]">Readiness</dt><dd className="text-right font-medium">{provider.ready ? "Configured" : reasonName(provider.reason_code)}</dd></div>
              <div className="flex justify-between gap-2"><dt className="text-[#5B607A]">Live daily cap</dt><dd className="text-right font-medium">{provider.live_daily_cap === null ? "Unavailable" : `${provider.live_daily_cap} attempt${provider.live_daily_cap === 1 ? "" : "s"} per UTC day`}</dd></div>
              {provider.allowlist_configured !== null && <div className="flex justify-between gap-2"><dt className="text-[#5B607A]">Live allowlist</dt><dd className="font-medium">{provider.allowlist_configured ? "Configured" : "Empty"}</dd></div>}
            </dl>
          </div>;
        })}
      </div>}
      <p className="text-xs text-[#5B607A]">Provider settings are managed on the backend. Live caps apply only to live sends. Readiness reflects configuration. A test send checks provider submission.</p>
    </DistributionPanel>
    <Can role="ADMIN"><ProviderProbe campaignId={campaignId} readiness={readiness.data} onRefresh={readiness.refresh} /></Can>
  </div>;
}

function ProviderProbe({ campaignId, readiness, onRefresh }: { campaignId: number; readiness?: Readiness; onRefresh: () => void }) {
  const [channel, setChannel] = useState<DistributionChannel>("EMAIL");
  const [destination, setDestination] = useState("");
  const [pending, setPending] = useState(false);
  const [confirmation, setConfirmation] = useState<{ channel: DistributionChannel; destination: string } | null>(null);
  const [result, setResult] = useState<ProbeResult | null>(null);
  const [error, setError] = useState("");
  const inFlight = useRef(false);

  async function dryRun() {
    if (inFlight.current) return;
    inFlight.current = true;
    setPending(true);
    setError("");
    setResult(null);
    try { setResult(await testProvider(campaignId, channel, destination.trim(), false)); }
    catch (failure) { setError(parseApiError(failure).message); }
    finally { setPending(false); inFlight.current = false; }
  }

  const summaries: Record<ProbeResult["result"], string> = {
    dry_run: "Dry run passed", simulated: "Test SMS simulated", accepted: "Test accepted by provider", failed: "Provider test failed",
  };

  return <DistributionPanel title="Administrator test send">
    <p className="text-sm text-[#5B607A]">Use a single test destination. A dry run checks the configuration and allowlist without submitting a message.</p>
    {error && <InlineAlert tone="error" title="Provider test failed">{error}</InlineAlert>}
    {result && <InlineAlert tone={result.result === "failed" ? "error" : "success"} title={summaries[result.result]}>
      {providerName(result.provider)}{result.reason_code ? ` · ${reasonName(result.reason_code)}` : ""}
      {result.provider_message_id && <p className="break-all">Provider message ID {result.provider_message_id}</p>}
      {result.result === "accepted" && <p>Check the destination for receipt.</p>}
    </InlineAlert>}
    <form onSubmit={event => { event.preventDefault(); void dryRun(); }} className="grid items-end gap-3 sm:grid-cols-[1fr_2fr_auto]">
      <label className={labelClass}><span>Test channel</span><select className={controlClass} value={channel} disabled={pending} onChange={event => {
        setChannel(event.target.value as DistributionChannel); setDestination(""); setResult(null); setError("");
      }}><option value="EMAIL">Email</option><option value="SMS">SMS</option></select></label>
      <label className={labelClass}><span>Test destination</span><input type={channel === "EMAIL" ? "email" : "tel"} className={controlClass}
        placeholder={channel === "EMAIL" ? "you@example.test" : "+12025550101"} autoComplete="off" required disabled={pending} maxLength={254} value={destination}
        onChange={event => { setDestination(event.target.value); setResult(null); setError(""); }} /></label>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="outline" isLoading={pending} disabled={!destination.trim() || !readiness?.[channel]?.ready}>Dry run</Button>
        <Button type="button" disabled={pending || result?.result !== "dry_run"}
          onClick={() => setConfirmation({ channel, destination: destination.trim() })}>Review test send</Button>
      </div>
    </form>
    {confirmation && <ConfirmActionDialog title="Submit the test message?" confirmLabel="Submit test" onClose={() => setConfirmation(null)}
      description={`The ${CHANNEL_LABEL[confirmation.channel]} provider will process one fixed test message.`}
      onConfirm={async () => { setResult(await testProvider(campaignId, confirmation.channel, confirmation.destination, true)); }}
      onSuccess={() => { setConfirmation(null); setDestination(""); onRefresh(); }} />}
  </DistributionPanel>;
}
