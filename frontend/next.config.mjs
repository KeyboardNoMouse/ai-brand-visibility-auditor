const basePath = process.env.PAGES_BASE_PATH || "";
export default {
  output: "export",
  basePath,
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
  devIndicators: false,
  experimental: { cpus: 2 },
};
