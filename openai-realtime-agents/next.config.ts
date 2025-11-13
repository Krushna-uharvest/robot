import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  allowedDevOrigins: [
    "localhost:3000",
    "127.0.0.1:3000",
    "192.168.77.200:8000",
    "192.168.77.200:3000",
  ],

  async rewrites() {
    return [
      {
        source: "/api/:path*", // proxy all /api/* requests
        destination: "http://192.168.77.200:8000/api/:path*", // your FastAPI backend
      },
    ];
  },
};

export default nextConfig;
