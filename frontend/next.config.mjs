/** @type {import('next').NextConfig} */
const api = process.env.ISRIP_API_INTERNAL_URL || "http://localhost:8000";
export default {
  output: "standalone",
  async rewrites() {
    // Browser calls /api/* on the same origin; Next forwards to FastAPI.
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
};
