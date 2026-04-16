import type { NextConfig } from "next";

/**
 * Day 5 (AWS Docker): set STATIC_EXPORT=1 during `docker build` so Next emits static `out/`.
 * Vercel: leave unset — keeps default Next behavior (middleware, no static export).
 */
const isAwsStaticExport = process.env.STATIC_EXPORT === "1";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  ...(isAwsStaticExport
    ? {
        output: "export" as const,
        images: { unoptimized: true },
      }
    : {}),
};

export default nextConfig;
