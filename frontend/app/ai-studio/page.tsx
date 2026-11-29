import { Suspense } from "react";
import { AiStudioPage } from "@/features/ai-studio/studio-page";
import { studioText } from "@/il8n/en/ai-studio";

export default function AiStudioRoute() {
  return (
    <Suspense fallback={<p className="p-6 text-sm" role="status">{studioText.loading}</p>}>
      <AiStudioPage />
    </Suspense>
  );
}
