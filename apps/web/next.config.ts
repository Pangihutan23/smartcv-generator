import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  async redirects() {
    return [
      // The local API trusts this exact frontend origin for session cookies.
      ...(process.env.NODE_ENV === "development" ? [{
        source: "/:path*",
        has: [{ type: "header" as const, key: "host", value: "127[.]0[.]0[.]1:3000" }],
        destination: "http://localhost:3000/:path*",
        permanent: false,
      }] : []),
      { source: "/", destination: "/dashboard", permanent: false },
    ];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
