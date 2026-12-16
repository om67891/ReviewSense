import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: process.env.DOCKER_BUILD === "1" ? "standalone" : undefined,
  images: {
    unoptimized: true,
  },
  async rewrites() {
    if (process.env.VERCEL && !process.env.INTERNAL_API_URL && !process.env.NEXT_PUBLIC_API_URL) {
      return [];
    }
    const apiBase = process.env.INTERNAL_API_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
    return [
      {
        source: "/api/v1/:path*",
        destination: `${apiBase}/api/v1/:path*`,
      },
      {
        source: "/health",
        destination: `${apiBase}/health`,
      },
      {
        source: "/ready",
        destination: `${apiBase}/ready`,
      },
    ];
  },
};

export default nextConfig;
