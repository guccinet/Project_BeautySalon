/** @type {import('next').NextConfig} */
const rawBackendUrl = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
const backendInternalUrl = rawBackendUrl.trim().replace(/\/+$/, "");

const nextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendInternalUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
