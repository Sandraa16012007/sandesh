import "@testing-library/jest-dom/vitest";
import React from "react";
import { vi, beforeEach, afterEach } from "vitest";

// ---------------------------------------------------------------------------
// Next.js navigation mock
// ---------------------------------------------------------------------------
const router = {
  replace: vi.fn(),
  push: vi.fn(),
  back: vi.fn(),
  prefetch: vi.fn(),
  beforePopState: vi.fn(),
};

const usePathname = vi.fn(() => "/");

export { router, usePathname };

vi.mock("next/navigation", () => ({
  useRouter: vi.fn(() => router),
  usePathname: () => usePathname(),
  useSearchParams: vi.fn(() => new URLSearchParams()),
  useParams: vi.fn(() => ({})),
}));

// ---------------------------------------------------------------------------
// next/image mock
// ---------------------------------------------------------------------------
vi.mock("next/image", () => ({
  default: React.forwardRef(function MockImage(
    props: { src?: string; alt?: string; width?: number; height?: number; className?: string; [key: string]: unknown },
    ref: React.Ref<HTMLImageElement>
  ) {
    return (
      <img
        ref={ref}
        src={props.src}
        alt={props.alt}
        width={props.width}
        height={props.height}
        className={props.className}
        style={{ display: "block" }}
      />
    );
  }),
  Static: React.forwardRef(function MockStaticImage() {
    return <img src="" alt="" style={{ display: "block" }} />;
  }),
}));

// ---------------------------------------------------------------------------
// Silence React 19 act warnings where tests intentionally fire updates
// ---------------------------------------------------------------------------
const originalError = console.error;
beforeEach(() => {
  console.error = (...args: unknown[]) => {
    const msg = String(args[0] ?? "");
    if (
      msg.includes("Warning: ReactDOM.render is no longer supported") ||
      msg.includes("Not strictly act-related") ||
      msg.includes("update not wrapped in act")
    ) {
      return;
    }
    originalError.apply(console, args);
  };
});

afterEach(() => {
  console.error = originalError;
});
