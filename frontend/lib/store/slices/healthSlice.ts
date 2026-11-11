import { createSlice, PayloadAction } from "@reduxjs/toolkit";

export type AppStatus = "loading" | "online" | "error";
export type DatabaseStatus = "loading" | "connected" | "error";
export type RedisStatus = "loading" | "healthy" | "error";

export interface HealthState {
  app: AppStatus;
  database: DatabaseStatus;
  redis: RedisStatus;
  lastChecked: string | null;
  errorMessage: string | null;
}

export interface HealthPayload {
  app: AppStatus;
  database: DatabaseStatus;
  redis: RedisStatus;
  lastChecked: string;
}

const initialState: HealthState = {
  app: "loading",
  database: "loading",
  redis: "loading",
  lastChecked: null,
  errorMessage: null,
};

const healthSlice = createSlice({
  name: "health",
  initialState,
  reducers: {
    setHealthStatus(state, action: PayloadAction<HealthPayload>) {
      state.app = action.payload.app;
      state.database = action.payload.database;
      state.redis = action.payload.redis;
      state.lastChecked = action.payload.lastChecked;
      state.errorMessage = null;
    },
    setHealthError(state, action: PayloadAction<string>) {
      state.app = "error";
      state.database = "error";
      state.redis = "error";
      state.errorMessage = action.payload;
      state.lastChecked = new Date().toISOString();
    },
  },
});

export const { setHealthStatus, setHealthError } = healthSlice.actions;
export default healthSlice.reducer;
