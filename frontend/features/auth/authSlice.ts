import { createSlice, PayloadAction } from "@reduxjs/toolkit";
import { UserSummary } from "@/types/auth";

export interface AuthState {
  accessToken: string | null;
  user: UserSummary | null;
  isAuthenticated: boolean;
  isBootstrapped: boolean;
  isLoading: boolean;
  error: string | null;
}

const initialState: AuthState = {
  accessToken: null,
  user: null,
  isAuthenticated: false,
  isBootstrapped: false,
  isLoading: false,
  error: null,
};

export const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    setAuthTokens(
      state,
      action: PayloadAction<{ accessToken: string; user?: UserSummary }>
    ) {
      state.accessToken = action.payload.accessToken;
      if (action.payload.user) {
        state.user = action.payload.user;
      }
      state.isAuthenticated = true;
      state.isBootstrapped = true;
      state.isLoading = false;
      state.error = null;
    },
    setAccessToken(state, action: PayloadAction<string>) {
      state.accessToken = action.payload;
      state.isAuthenticated = true;
      state.isBootstrapped = true;
      state.isLoading = false;
      state.error = null;
    },
    setUser(state, action: PayloadAction<UserSummary>) {
      state.user = action.payload;
    },
    clearAuth(state) {
      state.accessToken = null;
      state.user = null;
      state.isAuthenticated = false;
      state.isBootstrapped = true;
      state.isLoading = false;
      state.error = null;
    },
    setBootstrapped(state, action: PayloadAction<boolean>) {
      state.isBootstrapped = action.payload;
    },
    setAuthLoading(state, action: PayloadAction<boolean>) {
      state.isLoading = action.payload;
    },
    setAuthError(state, action: PayloadAction<string | null>) {
      state.error = action.payload;
      state.isLoading = false;
    },
  },
});

export const {
  setAuthTokens,
  setAccessToken,
  setUser,
  clearAuth,
  setBootstrapped,
  setAuthLoading,
  setAuthError,
} = authSlice.actions;

export default authSlice.reducer;

