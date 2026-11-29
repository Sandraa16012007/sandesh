// Django can wait up to 60 seconds for the AI service. Give the proxy time
// to return Django's response, including the time needed to save the draft.
export const API_PROXY_TIMEOUT_MS = 75_000;
export const AI_GENERATION_TIMEOUT_MS = 90_000;
