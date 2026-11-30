"use client";

import { useState, type KeyboardEvent } from "react";
import { skipToken } from "@reduxjs/toolkit/query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { useStudioCampaignQuery, useStudioCampaignsQuery } from "@/api/ai-studio";
import { AuthGate } from "@/components/auth/AuthGate";
import { SparklesIcon } from "@/components/icons";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CAMPAIGN_STATUS_BADGE_VARIANT } from "@/features/campaigns/constants";
import { InlineAlert } from "@/features/users/components/inline-alert";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { studioText as text } from "@/il8n/en/ai-studio";
import { ContentWorkspace } from "./content-workspace";
import { PersonalizationWorkspace } from "./personalization-workspace";
import { fieldClass, panelClass } from "./styles";
import { TranslationWorkspace } from "./translation-workspace";

type Tab = keyof typeof text.tabLabels;
const tabs = Object.keys(text.tabLabels) as Tab[];

export function AiStudioPage() {
  const params = useSearchParams();
  const campaignId = Number(params.get("campaign"));
  const selection = Number.isSafeInteger(campaignId) && campaignId > 0 ? campaignId : null;
  const tab = params.get("tab");
  const initialTab = tab === "translations" || tab === "personalization" ? tab : "content";
  const returnTo = new URLSearchParams();
  if (selection) returnTo.set("campaign", String(selection));
  if (initialTab !== "content") returnTo.set("tab", initialTab);
  if (initialTab === "translations") {
    for (const key of ["source", "job"]) {
      const value = Number(params.get(key));
      if (Number.isSafeInteger(value) && value > 0) returnTo.set(key, String(value));
    }
  }
  return (
    <AuthGate permission="campaigns.view" returnTo={returnTo.size ? `/ai-studio?${returnTo}` : "/ai-studio"}>
      <Studio selection={selection} initialTab={initialTab} />
    </AuthGate>
  );
}

function Studio({ selection, initialTab }: { selection: number | null; initialTab: Tab }) {
  const [query, setQuery] = useState({ search: "", page: 1 });
  const [tab, setTab] = useState<Tab>(initialTab);

  const search = useDebouncedValue(query.search.trim());
  const campaigns = useStudioCampaignsQuery({ search, page: query.page });
  const selected = useStudioCampaignQuery(selection ?? skipToken, { refetchOnMountOrArgChange: true });
  const options = campaigns.currentData?.results ?? [];
  const campaign = selected.currentData;

  function updateLocation(value: string, activeTab: Tab) {
    const params = new URLSearchParams();
    if (value) params.set("campaign", value);
    if (activeTab === "translations" || activeTab === "personalization") params.set("tab", activeTab);
    window.history.replaceState(null, "", params.size ? `/ai-studio?${params}` : "/ai-studio");
  }

  function selectTab(value: Tab) {
    setTab(value);
    updateLocation(selection ? String(selection) : "", value);
  }

  function handleTabKeys(event: KeyboardEvent<HTMLButtonElement>, current: Tab) {
    const index = tabs.indexOf(current);
    const positions: Record<string, number> = {
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    };
    if (!(event.key in positions)) return;
    event.preventDefault();
    const next = tabs[positions[event.key]];
    selectTab(next);
    document.getElementById(`studio-tab-${next}`)?.focus();
  }

  return (
    <AppShell title={text.title} breadcrumb={text.breadcrumb}>
      <div className="space-y-6 pb-12">
        <header className="flex items-start gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl border border-[#E9E2FB] bg-[#F5F3FF] text-[#6D4FD3]">
            <SparklesIcon size={21} />
          </span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#0F1222] sm:text-3xl">{text.title}</h1>
            <p className="mt-1 text-sm text-[#5B607A]">{text.description}</p>
          </div>
        </header>

        <section className={panelClass}>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block min-w-0 text-sm font-semibold">
              {text.findCampaign}
              <input
                type="search"
                className={fieldClass}
                value={query.search}
                placeholder={text.campaignSearchPlaceholder}
                onChange={(event) => setQuery({ search: event.target.value, page: 1 })}
              />
            </label>
            <label className="block min-w-0 text-sm font-semibold">
              {text.campaign}
              <select className={fieldClass} value={selection ?? ""} onChange={(event) => updateLocation(event.target.value, tab)}>
                <option value="">{text.chooseCampaign}</option>
                {selection && !options.some(({ id }) => selection === id) && (
                  <option value={selection}>{campaign ? `${campaign.code} · ${campaign.title}` : `#${selection}`}</option>
                )}
                {options.map(({ id, title, code }) => <option key={id} value={id}>{code} · {title}</option>)}
              </select>
            </label>
          </div>
          {campaigns.isFetching && <p role="status" className="mt-3 text-sm text-[#5B607A]">{text.campaignLoading}</p>}
          {campaigns.isError && (
            <InlineAlert tone="error" title={text.campaignError} className="mt-3">
              <Button variant="outline" size="sm" onClick={() => void campaigns.refetch()}>{text.retry}</Button>
            </InlineAlert>
          )}
          {campaigns.currentData && (
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {!options.length && <p className="text-sm text-[#5B607A]">{text.noCampaigns}</p>}
              {campaigns.currentData.previous && (
                <Button variant="outline" size="sm" onClick={() => setQuery({ ...query, page: query.page - 1 })}>{text.previous}</Button>
              )}
              {campaigns.currentData.next && (
                <Button variant="outline" size="sm" onClick={() => setQuery({ ...query, page: query.page + 1 })}>{text.next}</Button>
              )}
            </div>
          )}
          {campaign && (
            <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-[#E3E1F1] pt-3 text-sm text-[#5B607A]">
              <span>{campaign.category_display}</span>
              <Badge variant={CAMPAIGN_STATUS_BADGE_VARIANT[campaign.status] || "neutral"}>{campaign.status_display}</Badge>
              <Link href={`/campaigns/${campaign.id}`} className="ml-auto font-semibold text-[#6D4FD3] hover:underline">{text.openCampaign}</Link>
            </div>
          )}
        </section>

        <div
          role="tablist"
          aria-label={text.section}
          className="flex flex-wrap gap-x-1 border-b border-[#E3E1F1]"
        >
          {tabs.map((value) => (
            <button
              key={value}
              id={`studio-tab-${value}`}
              role="tab"
              type="button"
              aria-selected={tab === value}
              aria-controls={`studio-panel-${value}`}
              tabIndex={tab === value ? 0 : -1}
              onClick={() => selectTab(value)}
              onKeyDown={(event) => handleTabKeys(event, value)}
              className={`border-b-2 px-3 py-2.5 text-sm font-semibold sm:px-4 ${
                tab === value ? "border-[#6D4FD3] text-[#6D4FD3]" : "border-transparent text-[#5B607A] hover:text-[#0F1222]"
              }`}
            >
              {text.tabLabels[value]}
            </button>
          ))}
        </div>

        <section role="tabpanel" id="studio-panel-content" aria-labelledby="studio-tab-content" hidden={tab !== "content"}>
          {!selection ? (
            <p className={`${panelClass} text-sm text-[#5B607A]`}>{text.chooseDescription}</p>
          ) : selected.isError ? (
            <InlineAlert tone="error" title={text.selectedCampaignError}>
              <Button variant="outline" size="sm" onClick={() => void selected.refetch()}>{text.retry}</Button>
            </InlineAlert>
          ) : !campaign ? (
            <p className={panelClass} role="status">{text.campaignLoading}</p>
          ) : (
            <ContentWorkspace
              key={campaign.id}
              campaign={campaign}
            />
          )}
        </section>
        <section role="tabpanel" id="studio-panel-translations" aria-labelledby="studio-tab-translations" hidden={tab !== "translations"}>
          {tab === "translations" && (!selection ? (
            <p className={`${panelClass} text-sm text-[#5B607A]`}>{text.chooseDescription}</p>
          ) : selected.isError ? (
            <InlineAlert tone="error" title={text.selectedCampaignError}>
              <Button variant="outline" size="sm" onClick={() => void selected.refetch()}>{text.retry}</Button>
            </InlineAlert>
          ) : campaign ? (
            <TranslationWorkspace key={campaign.id} campaign={campaign} />
          ) : (
            <p className={panelClass} role="status">{text.campaignLoading}</p>
          ))}
        </section>
        <section role="tabpanel" id="studio-panel-personalization" aria-labelledby="studio-tab-personalization"
          hidden={tab !== "personalization"}>
          {tab === "personalization" && (!selection ? (
            <p className={`${panelClass} text-sm text-[#5B607A]`}>{text.chooseDescription}</p>
          ) : selected.isError ? (
            <InlineAlert tone="error" title={text.selectedCampaignError}>
              <Button variant="outline" size="sm" onClick={() => void selected.refetch()}>{text.retry}</Button>
            </InlineAlert>
          ) : campaign ? (
            <PersonalizationWorkspace key={campaign.id} campaign={campaign} />
          ) : (
            <p className={panelClass} role="status">{text.campaignLoading}</p>
          ))}
        </section>
        <section role="tabpanel" id="studio-panel-quality" aria-labelledby="studio-tab-quality" hidden={tab !== "quality"}
          className={panelClass}>
          <h2 className="font-semibold">{text.tabLabels.quality}</h2>
          <p className="mt-1 text-sm text-[#5B607A]">{text.future.quality}</p>
        </section>
      </div>
    </AppShell>
  );
}
