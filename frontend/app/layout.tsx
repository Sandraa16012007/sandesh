import type { Metadata } from "next";
import "./globals.css";
import { StoreProvider, MSWProvider, AuthBootstrap } from "@/providers";

export const metadata: Metadata = {
  title: "SANDESH — Mass Communication Platform",
  description: "AI-Powered Multilingual Mass Communication Platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col font-sans bg-[#F4F3FB] text-[#0F1222] antialiased">
        <StoreProvider>
          <MSWProvider>
            <AuthBootstrap>{children}</AuthBootstrap>
          </MSWProvider>
        </StoreProvider>
      </body>
    </html>
  );
}
