import { InlineAlert } from "@/features/users/components/inline-alert";
import type { Campaign } from "@/types/campaigns";
import { languageName, reasonName } from "./distribution-display";

export function ApprovalCopy({ campaign, showCopy = true }: { campaign: Campaign; showCopy?: boolean }) {
  const report = campaign.approval_summary;
  if (!report) return null;
  return <div className="space-y-3">
    {showCopy && !!report.delivery_warnings?.length && <InlineAlert tone="info" title="Delivery warnings for the current audience">
      <ul className="space-y-1">{report.delivery_warnings.map(item => <li key={JSON.stringify(item)}>
        {item.reason === "EMPTY_SEGMENT" ? "The target segment currently has no eligible recipients." :
          item.reason === "SEGMENT_UNAVAILABLE" ? "Choose an active target segment before approving." :
            [item.channel, item.language && languageName(item.language),
              `${item.count} ${item.count === 1 ? "recipient" : "recipients"}`,
              [reasonName(item.reason), item.placeholders?.join(", ")].filter(Boolean).join(" — "),
            ].filter(Boolean).join(" · ")}
      </li>)}</ul>
    </InlineAlert>}
    {report.issues.length > 0 && <InlineAlert tone="error" title="Copy needs attention">
      <ul className="space-y-1">{report.issues.map((item, index) => <li key={index}>
        {[item.channel, item.language && languageName(item.language), item.field].filter(Boolean).join(" · ")} — {item.message}
      </li>)}</ul>
      <Link className="underline" href={`/campaigns/${campaign.id}?tab=templates`}>Open Campaign Templates</Link>
    </InlineAlert>}
    {report.gaps.length > 0 && <details className="rounded-lg border border-[#E3E1F1] p-3 text-sm" open>
      <summary className="font-semibold">Audience languages without compatible copy</summary>
      <ul className="mt-2 space-y-1">{report.gaps.map(item => <li key={`${item.channel}:${item.language}`}>
        {item.channel} · {languageName(item.language)} · {item.count} {item.count === 1 ? "recipient" : "recipients"}
      </li>)}</ul>
    </details>}
    {showCopy && report.copies.map(copy => <details key={`${copy.template_id}:${copy.language}`} open className="rounded-lg border border-[#E3E1F1] p-3 text-sm">
      <summary className="font-semibold">{copy.channel} · {languageName(copy.language)}</summary>
      {copy.subject && <p className="mt-2 break-words font-medium">{copy.subject}</p>}
      <p className="mt-1 whitespace-pre-wrap break-words">{copy.body}</p>
    </details>)}
  </div>;
}
import Link from "next/link";
