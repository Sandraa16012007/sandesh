import { createSlice, createAsyncThunk, PayloadAction } from "@reduxjs/toolkit";
import { UserProfile, UserSummary } from "@/types/auth";

export type AuthStatus = "initializing" | "authenticated" | "unauthenticated";

export interface AuthState {
  accessToken: string | null;
  user: UserProfile | null;
  /** Explicit session lifecycle status. */
  status: AuthStatus;
  isAuthenticated: boolean;
  isBootstrapped: boolean;
  isLoading: boolean;
  isLoadingProfile: boolean;
  error: string | null;
}

const initialState: AuthState = {
  accessToken: null,
  user: null,
  status: "initializing",
  isAuthenticated: false,
  isBootstrapped: false,
  isLoading: false,
  isLoadingProfile: false,
  error: null,
};

/**
 * Async thunk to fetch the current user profile and permissions
 * from /api/v1/auth/me/.
 */
export const fetchCurrentUser = createAsyncThunk<
  UserProfile,
  void,
  { rejectValue: string }
>("auth/fetchCurrentUser", async (_, { rejectWithValue }) => {
  try {
    const { getMeApi } = await import("@/api/auth");
    const profile = await getMeApi();
    return profile;
  } catch (err: unknown) {
    const errorMsg =
      (err as { response?: { data?: { error?: { message?: string } } } })
        ?.response?.data?.error?.message ||
      (err as Error)?.message ||
      "Failed to load user profile";
    return rejectWithValue(errorMsg);
  }
});

export const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    setAuthTokens(
      state,
      action: PayloadAction<{ accessToken: string; user?: UserSummary | UserProfile }>
    ) {
      state.accessToken = action.payload.accessToken;
      if (action.payload.user) {
        state.user = {
          ...action.payload.user,
          permissions: action.payload.user.permissions || [],
        };
      }
      state.isAuthenticated = true;
      state.status = "authenticated";
      state.isBootstrapped = true;
      state.isLoading = false;
      state.error = null;
    },
    setAccessToken(state, action: PayloadAction<string>) {
      state.accessToken = action.payload;
      state.isAuthenticated = true;
      state.status = "authenticated";
      state.isLoading = false;
      state.error = null;
    },
    setUser(state, action: PayloadAction<UserProfile | UserSummary>) {
      state.user = {
        ...action.payload,
        permissions: action.payload.permissions || [],
      };
      state.isAuthenticated = true;
      state.status = "authenticated";
      state.isLoadingProfile = false;
    },
    setUserPermissions(state, action: PayloadAction<string[]>) {
      if (state.user) {
        state.user.permissions = action.payload;
      }
    },
    clearAuth(state) {
      state.accessToken = null;
      state.user = null;
      state.status = "unauthenticated";
      state.isAuthenticated = false;
      state.isBootstrapped = true;
      state.isLoading = false;
      state.isLoadingProfile = false;
      state.error = null;
    },
    setBootstrapped(state, action: PayloadAction<boolean>) {
      state.isBootstrapped = action.payload;
    },
    setAuthLoading(state, action: PayloadAction<boolean>) {
      state.isLoading = action.payload;
    },
    setProfileLoading(state, action: PayloadAction<boolean>) {
      state.isLoadingProfile = action.payload;
    },
    setAuthError(state, action: PayloadAction<string | null>) {
      state.error = action.payload;
      state.isLoading = false;
      state.isLoadingProfile = false;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchCurrentUser.pending, (state) => {
        state.isLoadingProfile = true;
        state.error = null;
      })
      .addCase(fetchCurrentUser.fulfilled, (state, action) => {
        state.user = action.payload;
        state.isLoadingProfile = false;
        state.isAuthenticated = true;
        state.status = "authenticated";
        state.isBootstrapped = true;
        state.error = null;
      })
      .addCase(fetchCurrentUser.rejected, (state, action) => {
        state.isLoadingProfile = false;
        state.isBootstrapped = true;
        // Invalidate auth session if profile cannot be verified
        state.accessToken = null;
        state.user = null;
        state.status = "unauthenticated";
        state.isAuthenticated = false;
        state.error = action.payload || "Session expired or rejected";
      });
  },
});

export const {
  setAuthTokens,
  setAccessToken,
  setUser,
  setUserPermissions,
  clearAuth,
  setBootstrapped,
  setAuthLoading,
  setProfileLoading,
  setAuthError,
} = authSlice.actions;

export default authSlice.reducer;
