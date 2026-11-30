import { studioText } from "@/il8n/en/ai-studio";

export type StudioTab = keyof typeof studioText.tabLabels;
export const studioTabs = Object.keys(studioText.tabLabels) as StudioTab[];
const pinKeys = ["source", "job", "translation", "analysis", "optimization", "copy"] as const;
type StudioPins = Partial<Record<typeof pinKeys[number], number | null>>;

export function positiveId(value: string | null): number | null {
  const id = Number(value);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
}

export function studioTab(value: string | null): StudioTab {
  return studioTabs.find((tab) => tab === value) ?? "content";
}

export function studioHref(campaign: number | null, tab: StudioTab, pins: StudioPins = {}) {
  const params = new URLSearchParams();
  if (campaign) params.set("campaign", String(campaign));
  if (tab !== "content") params.set("tab", tab);
  if (campaign) {
    for (const key of pinKeys) {
      if (pins[key]) params.set(key, String(pins[key]));
    }
  }
  return params.size ? `/ai-studio?${params}` : "/ai-studio";
}

export function readStudioPins(params: Pick<URLSearchParams, "get">): StudioPins {
  return Object.fromEntries(pinKeys.map((key) => [key, positiveId(params.get(key))]));
}

export function selectStudioCopy(pins: StudioPins, tab?: StudioTab, campaignId?: number) {
  const params = new URLSearchParams(window.location.search);
  const campaign = positiveId(params.get("campaign"));
  if (campaignId && campaignId !== campaign) return;
  const current = readStudioPins(params);
  if (pins.source && pins.source !== current.source) {
    delete current.job;
    delete current.translation;
    delete current.analysis;
    delete current.optimization;
    delete current.copy;
  }
  const href = studioHref(campaign, tab ?? studioTab(params.get("tab")), { ...current, ...pins });
  window.history.replaceState(null, "", href);
}
