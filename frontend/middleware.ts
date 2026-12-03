import { NextRequest, NextResponse } from "next/server";

export function middleware(req: NextRequest) {
  if (req.cookies.get("token")) return;
  // req.url luôn là localhost:3000 khi chạy sau Tailscale Funnel: lấy tên miền khách đang mở từ header
  const host = req.headers.get("host") ?? req.nextUrl.host;
  return NextResponse.redirect(new URL("/login", `${req.nextUrl.protocol}//${host}`));
}

export const config = { matcher: ["/", "/dashboard/:path*", "/reviews/:path*", "/import/:path*", "/stores/:path*", "/compare/:path*", "/account/:path*"] };
