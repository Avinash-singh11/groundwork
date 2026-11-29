import type { NextConfig } from "next";

// In development the browser calls /api/* on the Next.js server, which forwards it to the backend.
// BACKEND_URL = where the FastAPI backend is. Default: the VM's API through an SSH tunnel on laptop port 8010
// (8000 is often taken by other local apps). Same origin for the browser, so no CORS is needed in dev.
// Production (Day 7) sets NEXT_PUBLIC_API_URL instead and the browser calls the HTTPS API directly.
const backend = (process.env.BACKEND_URL ?? "http://127.0.0.1:8010").replace(/\/$/, "");

const nextConfig: NextConfig = {
  compress: false, // gzip can hold back small chunks; the answer must arrive token by token
  agentRules: false, // don't let `next dev` write an AGENTS.md file into the repo
  devIndicators: false, // the floating dev badge covers the sidebar
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
