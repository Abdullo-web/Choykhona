// Настройки Next.js.
// - Сборка (npm run build): готовые файлы в папке out/, их отдаёт nginx (сервер Next.js не нужен — API у нас на FastAPI).
// - Разработка (npm run dev): запросы /api передаются на backend (по умолчанию http://localhost:8000).
const isDev = process.env.NODE_ENV === 'development'
const backend = process.env.API_PROXY_TARGET || 'http://localhost:8000'

const nextConfig = {
  reactStrictMode: true,
  ...(isDev
    ? { rewrites: async () => [{ source: '/api/:path*', destination: `${backend}/api/:path*` }] }
    : { output: 'export', images: { unoptimized: true } }),
}

export default nextConfig
