import type { NextConfig } from "next";

// The FastAPI back end (../api). Browser calls go to /api/* on this server and are
// forwarded there, so the session cookie stays same-origin.
const API_URL = process.env.MISE_API_URL ?? "http://127.0.0.1:8002";

const nextConfig: NextConfig = {
  // Hide the idle Next.js badge so it doesn't appear in demos and screenshots. Errors still show.
  devIndicators: false,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
};

export default nextConfig;
