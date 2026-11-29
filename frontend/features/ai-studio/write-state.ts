import { createSlice, type PayloadAction } from "@reduxjs/toolkit";
import { clearAuth, fetchCurrentUser } from "@/features/auth/authSlice";
import type { GeneratedDraft } from "@/types/ai-studio";

export type DraftOperation = GeneratedDraft["operation"] | "shorten" | "expand";

interface WriteAttempt {
  signature: string;
  key: string;
  pending: DraftOperation | null;
}

interface WriteState {
  byCampaign: Record<number, WriteAttempt | undefined>;
  quota: { startedAt: number; until: number };
}

const initialState: WriteState = { byCampaign: {}, quota: { startedAt: 0, until: 0 } };

const draftWrites = createSlice({
  name: "draftWrites",
  initialState,
  reducers: {
    draftWriteStarted(state, action: PayloadAction<WriteAttempt & { campaignId: number }>) {
      const { campaignId, ...attempt } = action.payload;
      state.byCampaign[campaignId] = attempt;
    },
    draftWriteFinished(state, action: PayloadAction<{
      campaignId: number;
      key: string;
      keepKey: boolean;
      quota?: WriteState["quota"];
    }>) {
      const { campaignId, key, keepKey, quota } = action.payload;
      const attempt = state.byCampaign[campaignId];
      if (attempt?.key !== key) return;
      if (keepKey) attempt.pending = null;
      else delete state.byCampaign[campaignId];
      if (quota && quota.until > state.quota.until) state.quota = quota;
    },
  },
  extraReducers: (build) => {
    build.addCase(clearAuth, () => initialState);
    build.addCase(fetchCurrentUser.rejected, () => initialState);
  },
});

export const { draftWriteStarted, draftWriteFinished } = draftWrites.actions;
export default draftWrites.reducer;
