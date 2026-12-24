"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { fetchCampaignAnalyticsApi } from "@/api/analytics";
import { listCampaignsApi } from "@/api/campaigns";
import { AuthGate } from "@/components/auth/AuthGate";
import { AppShell } from "@/components/layout/app-shell";
import {
  AnalyticsIcon,
  CampaignsIcon,
  CheckCircleIcon,
  RefreshIcon,
  UsersIcon,
} from "@/components/icons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CAMPAIGN_STATUS_BADGE_VARIANT } from "@/features/campaigns/constants";
import { InlineAlert } from "@/features/users/components/inline-alert";
import type {
  AnalyticsQueryParams,
  AnalyticsRateMetric,
  CampaignAnalyticsResponse,
  DateBreakdownItem,
} from "@/types/analytics";
import type { Campaign } from "@/types/campaigns";

type DatePreset = "7d" | "30d" | "90d" | "all" | "custom";

const CHANNEL_LABELS: Record<string, string> = {
  EMAIL: "Email",
  SMS: "SMS",
  WHATSAPP: "WhatsApp",
  PUSH: "Web Push",
};

const CHANNEL_COLORS: Record<string, string> = {
  EMAIL: "#6D4FD3",
  SMS: "#0284C7",
  WHATSAPP: "#059669",
  PUSH: "#D97706",
};

const SENTIMENT_META = [
  { key: "positive" as const, label: "Positive", color: "#10B981", bg: "bg-emerald-50 text-emerald-700" },
  { key: "neutral" as const, label: "Neutral", color: "#64748B", bg: "bg-slate-100 text-slate-700" },
  { key: "mixed" as const, label: "Mixed", color: "#F59E0B", bg: "bg-amber-50 text-amber-700" },
  { key: "negative" as const, label: "Negative", color: "#EF4444", bg: "bg-red-50 text-red-700" },
];

function utcPresetDates(days: number): { start_date: string; end_date: string } {
  const end = new Date();
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - (days - 1));
  end.setUTCDate(end.getUTCDate() + 1);
  return {
    start_date: start.toISOString().slice(0, 10),
    end_date: end.toISOString().slice(0, 10),
  };
}

function formatRate(metric: AnalyticsRateMetric | undefined): string {
  if (!metric || metric.state !== "measured" || metric.value === null) return "—";
  return `${(metric.value * 100).toFixed(1)}%`;
}

function formatPercent(numerator: number, denominator: number): string {
  if (!denominator) return "0.0%";
  return `${((numerator / denominator) * 100).toFixed(1)}%`;
}

function DateTrendChart({ data }: { data: DateBreakdownItem[] }) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  if (!data.length) {
    return (
      <div className="flex h-60 items-center justify-center rounded-xl border border-dashed border-[#E3E1F1] bg-[#FAF9FD] text-sm text-[#5B607A]">
        No scheduled delivery activity in the selected window.
      </div>
    );
  }

  const maxVal = Math.max(
    1,
    ...data.map((d) => Math.max(d.messages, d.confirmed_deliveries, d.confirmed_reach))
  );

  const visible = data.slice(-14);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-[#5B607A]">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#C4B5FD]" />
            Total Messages
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#6D4FD3]" />
            Confirmed Deliveries
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#2DD4BF]" />
            Audience Reached
          </span>
        </div>
        {hoveredIdx !== null && visible[hoveredIdx] && (
          <span className="rounded-lg bg-[#F4F0FD] px-2.5 py-1 font-medium text-[#6D4FD3]">
            {visible[hoveredIdx].date}: {visible[hoveredIdx].messages} msgs ·{" "}
            {visible[hoveredIdx].confirmed_deliveries} delivered ·{" "}
            {visible[hoveredIdx].confirmed_reach} reached ·{" "}
            {visible[hoveredIdx].engagement.visit} visits
          </span>
        )}
      </div>

      <div className="flex h-56 items-end gap-2 border-b border-[#E3E1F1] pb-2 pt-4">
        {visible.map((item, idx) => {
          const msgH = Math.max(4, Math.round((item.messages / maxVal) * 100));
          const delH = Math.max(item.confirmed_deliveries > 0 ? 4 : 0, Math.round((item.confirmed_deliveries / maxVal) * 100));
          const reachH = Math.max(item.confirmed_reach > 0 ? 4 : 0, Math.round((item.confirmed_reach / maxVal) * 100));
          const shortDate = item.date.slice(5);
          return (
            <div
              key={item.date}
              onMouseEnter={() => setHoveredIdx(idx)}
              onMouseLeave={() => setHoveredIdx(null)}
              className="group flex flex-1 flex-col items-center gap-1.5 h-full justify-end min-w-[28px]"
            >
              <div className="flex w-full max-w-[38px] items-end justify-center gap-0.5 h-full">
                <div
                  title={`${item.date} Total: ${item.messages}`}
                  style={{ height: `${msgH}%` }}
                  className="w-1/3 rounded-t bg-[#C4B5FD] transition-opacity group-hover:opacity-80"
                />
                <div
                  title={`${item.date} Delivered: ${item.confirmed_deliveries}`}
                  style={{ height: `${delH}%` }}
                  className="w-1/3 rounded-t bg-[#6D4FD3] transition-opacity group-hover:opacity-80"
                />
                <div
                  title={`${item.date} Reached: ${item.confirmed_reach}`}
                  style={{ height: `${reachH}%` }}
                  className="w-1/3 rounded-t bg-[#2DD4BF] transition-opacity group-hover:opacity-80"
                />
              </div>
              <span className="text-[10px] font-medium text-[#5B607A]">{shortDate}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function AnalyticsPageContent() {
  const [preset, setPreset] = useState<DatePreset>("30d");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [campaignId, setCampaignId] = useState<string>("");
  const [channel, setChannel] = useState<string>("");
  const [providerMode, setProviderMode] = useState<string>("");

  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [analytics, setAnalytics] = useState<CampaignAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    let active = true;
    listCampaignsApi({ page_size: 100 })
      .then((res) => {
        if (active) setCampaigns(res.results);
      })
      .catch(() => {
        /* Campaign filter list is optional */
      });
    return () => {
      active = false;
    };
  }, []);

  const queryParams = useMemo<AnalyticsQueryParams>(() => {
    const params: AnalyticsQueryParams = {};
    if (preset === "7d") Object.assign(params, utcPresetDates(7));
    else if (preset === "30d") Object.assign(params, utcPresetDates(30));
    else if (preset === "90d") Object.assign(params, utcPresetDates(90));
    else if (preset === "custom") {
      if (customStart) params.start_date = customStart;
      if (customEnd) params.end_date = customEnd;
    }
    if (campaignId) params.campaign_id = Number(campaignId);
    if (channel) params.channel = channel;
    if (providerMode) params.provider_mode = providerMode;
    return params;
  }, [preset, customStart, customEnd, campaignId, channel, providerMode]);

  const [refreshNonce, setRefreshNonce] = useState(0);

  const loadAnalytics = useCallback(() => {
    setLoading(true);
    setError("");
    setRefreshNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    fetchCampaignAnalyticsApi(queryParams, controller.signal)
      .then((data) => {
        setAnalytics(data);
        setError("");
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err?.response?.data?.error?.message || err?.message || "Failed to load analytics.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [queryParams, refreshNonce]);

  const totals = analytics?.totals;
  const totalSentiment = useMemo(() => {
    if (!totals) return 0;
    const l = totals.sentiment.labels;
    return l.positive + l.neutral + l.negative + l.mixed;
  }, [totals]);

  const insights = useMemo(() => {
    if (!analytics || !totals) return [];
    const list: string[] = [];
    if (totals.messages > 0) {
      list.push(
        `${totals.confirmed_reach.toLocaleString()} of ${totals.targeted_recipients.toLocaleString()} targeted recipients confirmed reached (${formatPercent(totals.confirmed_reach, totals.targeted_recipients)}).`
      );
    }
    if (analytics.by_channel.length > 0) {
      const topChannel = [...analytics.by_channel].sort((a, b) => b.confirmed_deliveries - a.confirmed_deliveries)[0];
      list.push(
        `Top channel by confirmed deliveries: ${CHANNEL_LABELS[topChannel.channel] ?? topChannel.channel} (${topChannel.confirmed_deliveries.toLocaleString()} delivered).`
      );
    }
    if (analytics.by_campaign.length > 0) {
      const topCampaign = [...analytics.by_campaign].sort((a, b) => b.confirmed_reach - a.confirmed_reach)[0];
      list.push(
        `Highest reach campaign: ${topCampaign.campaign_code} — ${topCampaign.campaign_title} (${topCampaign.confirmed_reach.toLocaleString()} reached).`
      );
    }
    if (totals.fallback_messages > 0) {
      list.push(`${totals.fallback_messages.toLocaleString()} messages used default/English language fallback.`);
    }
    return list;
  }, [analytics, totals]);

  return (
    <AuthGate permission="campaigns.view">
      <AppShell title="Analytics" breadcrumb="Analytics">
        <div className="space-y-6 pb-12">
          {/* Header */}
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0F1222]">
                Delivery & Engagement Analytics
              </h1>
              <p className="mt-1 text-sm text-[#5B607A]">
                Analyze audience reach, delivery performance, engagement rates, and sentiment across campaigns and dates.
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => loadAnalytics()}
              disabled={loading}
              className="self-start sm:self-auto"
            >
              <RefreshIcon size={15} className="mr-1.5" />
              Refresh
            </Button>
          </div>

          {/* Filter Bar */}
          <div className="rounded-2xl border border-[#E3E1F1] bg-white p-4 shadow-xs">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] mb-1">
                  Date Window (UTC)
                </label>
                <select
                  value={preset}
                  onChange={(e) => setPreset(e.target.value as DatePreset)}
                  className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                >
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                  <option value="90d">Last 90 days</option>
                  <option value="all">All time</option>
                  <option value="custom">Custom range</option>
                </select>
              </div>

              {preset === "custom" && (
                <>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] mb-1">
                      Start Date
                    </label>
                    <input
                      type="date"
                      value={customStart}
                      onChange={(e) => setCustomStart(e.target.value)}
                      className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] mb-1">
                      End Date (excl.)
                    </label>
                    <input
                      type="date"
                      value={customEnd}
                      onChange={(e) => setCustomEnd(e.target.value)}
                      className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                    />
                  </div>
                </>
              )}

              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] mb-1">
                  Campaign
                </label>
                <select
                  value={campaignId}
                  onChange={(e) => setCampaignId(e.target.value)}
                  className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                >
                  <option value="">All campaigns</option>
                  {campaigns.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.code} · {c.title}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] mb-1">
                  Channel
                </label>
                <select
                  value={channel}
                  onChange={(e) => setChannel(e.target.value)}
                  className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                >
                  <option value="">All channels</option>
                  <option value="EMAIL">Email</option>
                  <option value="SMS">SMS</option>
                  <option value="WHATSAPP">WhatsApp</option>
                  <option value="PUSH">Web Push</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wider text-[#5B607A] mb-1">
                  Provider Mode
                </label>
                <select
                  value={providerMode}
                  onChange={(e) => setProviderMode(e.target.value)}
                  className="w-full rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-2 text-sm text-[#0F1222] focus:border-[#6D4FD3] focus:outline-none"
                >
                  <option value="">All modes</option>
                  <option value="live">Live</option>
                  <option value="mailpit">Mailpit</option>
                  <option value="simulated">Simulated</option>
                  <option value="fixture">Fixture</option>
                </select>
              </div>
            </div>
          </div>

          {error && <InlineAlert tone="error" title="Could not load analytics">{error}</InlineAlert>}

          {/* KPI Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                  Audience Reached
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#F4F0FD] text-[#6D4FD3]">
                  <UsersIcon size={17} />
                </span>
              </div>
              <p className="mt-3 text-3xl font-bold tracking-tight text-[#0F1222]">
                {loading ? "—" : (totals?.confirmed_reach ?? 0).toLocaleString()}
              </p>
              <p className="mt-1 text-xs text-[#5B607A]">
                {totals ? `${totals.targeted_recipients.toLocaleString()} targeted · ${formatPercent(totals.confirmed_reach, totals.targeted_recipients)} reached` : "Loading reach…"}
              </p>
            </div>

            <div className="rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                  Confirmed Deliveries
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#E0F7FA] text-[#0284C7]">
                  <CheckCircleIcon size={17} />
                </span>
              </div>
              <p className="mt-3 text-3xl font-bold tracking-tight text-[#0F1222]">
                {loading ? "—" : (totals?.confirmed_deliveries ?? 0).toLocaleString()}
              </p>
              <p className="mt-1 text-xs text-[#5B607A]">
                {totals ? `${totals.messages.toLocaleString()} total · ${formatPercent(totals.confirmed_deliveries, totals.messages)} delivery rate` : "Loading deliveries…"}
              </p>
            </div>

            <div className="rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                  Engagement & CTR
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#F4F0FD] text-[#6D4FD3]">
                  <AnalyticsIcon size={17} />
                </span>
              </div>
              <p className="mt-3 text-3xl font-bold tracking-tight text-[#0F1222]">
                {loading ? "—" : formatRate(totals?.rates.ctr)}
              </p>
              <p className="mt-1 text-xs text-[#5B607A]">
                {totals ? `${totals.engagement.visit.toLocaleString()} visits · ${totals.engagement.provider_open.toLocaleString()} opens (${formatRate(totals.rates.open_rate)})` : "Loading engagement…"}
              </p>
            </div>

            <div className="rounded-2xl border border-[#E3E1F1] bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wider text-[#5B607A]">
                  Feedback & Responses
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#F4F0FD] text-[#6D4FD3]">
                  <CampaignsIcon size={17} />
                </span>
              </div>
              <p className="mt-3 text-3xl font-bold tracking-tight text-[#0F1222]">
                {loading ? "—" : (totals?.engagement.feedback ?? 0).toLocaleString()}
              </p>
              <p className="mt-1 text-xs text-[#5B607A]">
                {totals ? `Response rate ${formatRate(totals.rates.response_rate)} · ${totals.sentiment.labels.positive} positive` : "Loading feedback…"}
              </p>
            </div>
          </div>

          {/* Key Insights Banner */}
          {insights.length > 0 && (
            <div className="rounded-2xl border border-[#E9E2FB] bg-[#FAF9FD] p-5">
              <h2 className="text-sm font-semibold text-[#0F1222]">Key Insights</h2>
              <ul className="mt-2 grid gap-1.5 sm:grid-cols-2 text-xs text-[#5B607A]">
                {insights.map((line) => (
                  <li key={line} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#6D4FD3]" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Date-wise Trend Chart */}
          <div className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-[#0F1222]">Date-Wise Delivery & Reach Trend</h2>
                <p className="text-xs text-[#5B607A]">
                  Grouped by UTC scheduled run date (up to last 14 active dates shown)
                </p>
              </div>
            </div>
            <DateTrendChart data={analytics?.by_date ?? []} />
          </div>

          {/* Channel & Sentiment / Language Breakdowns */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Channel Performance */}
            <div className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
              <h2 className="text-base font-semibold text-[#0F1222]">Channel Breakdown</h2>
              <p className="mt-0.5 text-xs text-[#5B607A]">Delivery, audience reach, and click-through by channel</p>
              <div className="mt-5 space-y-4">
                {!analytics?.by_channel.length ? (
                  <p className="text-sm text-[#5B607A]">No channel data for the selected filters.</p>
                ) : (
                  analytics.by_channel.map((item) => {
                    const pct = item.messages ? Math.round((item.confirmed_deliveries / item.messages) * 100) : 0;
                    const color = CHANNEL_COLORS[item.channel] ?? "#6D4FD3";
                    return (
                      <div key={item.channel} className="space-y-1.5">
                        <div className="flex items-center justify-between text-sm">
                          <span className="font-semibold text-[#0F1222]">
                            {CHANNEL_LABELS[item.channel] ?? item.channel}
                          </span>
                          <span className="text-xs text-[#5B607A]">
                            {item.confirmed_deliveries}/{item.messages} delivered ({pct}%) · {item.confirmed_reach} reached · CTR {formatRate(item.rates.ctr)}
                          </span>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-[#F4F3FB]">
                          <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, backgroundColor: color }} />
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            {/* Sentiment & Language */}
            <div className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs space-y-6">
              <div>
                <h2 className="text-base font-semibold text-[#0F1222]">Feedback Sentiment</h2>
                <p className="mt-0.5 text-xs text-[#5B607A]">
                  {totalSentiment} classified responses ({totals?.sentiment.statuses.pending ?? 0} pending)
                </p>
                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {SENTIMENT_META.map((s) => {
                    const count = totals?.sentiment.labels[s.key] ?? 0;
                    return (
                      <div key={s.key} className="rounded-xl border border-[#E3E1F1] p-3">
                        <span className={`inline-block rounded-full px-2 py-0.5 text-[11px] font-semibold ${s.bg}`}>
                          {s.label}
                        </span>
                        <p className="mt-2 text-xl font-bold text-[#0F1222]">{count}</p>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-[#0F1222]">Language Distribution</h3>
                <div className="mt-2.5 flex flex-wrap gap-2">
                  {!analytics?.by_sent_language.length ? (
                    <span className="text-xs text-[#5B607A]">No language records yet.</span>
                  ) : (
                    analytics.by_sent_language.map((lang) => (
                      <span
                        key={lang.sent_language ?? "unknown"}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-[#E3E1F1] bg-[#FAF9FD] px-3 py-1.5 text-xs font-medium text-[#0F1222]"
                      >
                        <span className="uppercase font-semibold text-[#6D4FD3]">
                          {lang.sent_language ?? "N/A"}
                        </span>
                        <span>{lang.confirmed_reach} reached</span>
                        <span className="text-[#9EA2B8]">({lang.messages} msgs)</span>
                      </span>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Campaign-wise Breakdown Table */}
          <div className="rounded-2xl border border-[#E3E1F1] bg-white p-6 shadow-xs">
            <div className="mb-4">
              <h2 className="text-base font-semibold text-[#0F1222]">Campaign-Wise Performance</h2>
              <p className="text-xs text-[#5B607A]">
                Reach, delivery, and engagement breakdown per campaign
              </p>
            </div>

            {!analytics?.by_campaign.length ? (
              <p className="text-sm text-[#5B607A]">No campaign delivery records match the current filters.</p>
            ) : (
              <div className="overflow-x-auto rounded-xl border border-[#E3E1F1]">
                <table className="w-full min-w-[780px] text-left text-sm">
                  <thead className="bg-[#F4F3FB] text-xs font-semibold text-[#5B607A]">
                    <tr>
                      <th className="px-4 py-3">Campaign</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3 text-right">Audience Reached</th>
                      <th className="px-4 py-3 text-right">Delivered / Total</th>
                      <th className="px-4 py-3 text-right">Open Rate</th>
                      <th className="px-4 py-3 text-right">CTR</th>
                      <th className="px-4 py-3 text-right">Response Rate</th>
                      <th className="px-4 py-3 text-right">Positive</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E3E1F1]">
                    {analytics.by_campaign.map((row) => (
                      <tr key={row.campaign_id} className="hover:bg-[#FAF9FD]">
                        <td className="px-4 py-3">
                          <Link
                            href={`/campaigns/${row.campaign_id}`}
                            className="font-semibold text-[#6D4FD3] hover:underline"
                          >
                            {row.campaign_code}
                          </Link>
                          <p className="text-xs text-[#5B607A]">{row.campaign_title}</p>
                        </td>
                        <td className="px-4 py-3">
                          <Badge
                            size="sm"
                            variant={
                              CAMPAIGN_STATUS_BADGE_VARIANT[
                                row.campaign_status as keyof typeof CAMPAIGN_STATUS_BADGE_VARIANT
                              ] ?? "neutral"
                            }
                          >
                            {row.campaign_status.replaceAll("_", " ")}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-right font-medium text-[#0F1222]">
                          {row.confirmed_reach.toLocaleString()}{" "}
                          <span className="text-xs text-[#5B607A]">
                            / {row.targeted_recipients.toLocaleString()}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right text-[#0F1222]">
                          {row.confirmed_deliveries.toLocaleString()}{" "}
                          <span className="text-xs text-[#5B607A]">/ {row.messages.toLocaleString()}</span>
                        </td>
                        <td className="px-4 py-3 text-right text-[#0F1222]">{formatRate(row.rates.open_rate)}</td>
                        <td className="px-4 py-3 text-right text-[#0F1222]">{formatRate(row.rates.ctr)}</td>
                        <td className="px-4 py-3 text-right text-[#0F1222]">{formatRate(row.rates.response_rate)}</td>
                        <td className="px-4 py-3 text-right text-[#0F1222]">{row.sentiment.labels.positive}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </AppShell>
    </AuthGate>
  );
}
