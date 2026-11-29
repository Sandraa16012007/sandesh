import { configureStore, createListenerMiddleware, isAnyOf } from "@reduxjs/toolkit";
import { TypedUseSelectorHook, useDispatch, useSelector } from "react-redux";
import healthReducer from "./slices/healthSlice";
import uiReducer from "./slices/uiSlice";
import authReducer, { clearAuth, fetchCurrentUser } from "@/features/auth/authSlice";
import { aiStudioApi } from "@/api/ai-studio";
import draftWritesReducer from "@/features/ai-studio/write-state";

const sessionListener = createListenerMiddleware();
sessionListener.startListening({
  matcher: isAnyOf(clearAuth, fetchCurrentUser.rejected),
  effect: (_, { dispatch }) => {
    dispatch(aiStudioApi.util.resetApiState());
  },
});

export const store = configureStore({
  reducer: {
    health: healthReducer,
    ui: uiReducer,
    auth: authReducer,
    draftWrites: draftWritesReducer,
    [aiStudioApi.reducerPath]: aiStudioApi.reducer,
  },
  middleware: (getDefaultMiddleware) => getDefaultMiddleware().prepend(sessionListener.middleware).concat(aiStudioApi.middleware),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;

export const useAppDispatch = () => useDispatch<AppDispatch>();
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;

