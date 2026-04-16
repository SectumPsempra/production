import { clerkMiddleware } from '@clerk/nextjs/server';

/**
 * Keeps Clerk session/auth in sync on the Edge. Without this, some setups hit
 * "Invalid state" from useAuth() on client navigations (e.g. /product).
 *
 * `/api` is excluded so Vercel can route those requests to the Python serverless
 * function (Bearer JWT auth), not the Next middleware chain.
 */
export default clerkMiddleware();

export const config = {
  matcher: [
    '/((?!api|_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|css|js)$).*)',
  ],
};
