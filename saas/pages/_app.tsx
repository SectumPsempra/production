import { ClerkProvider } from '@clerk/nextjs';
import type { AppProps } from 'next/app';
import 'react-datepicker/dist/react-datepicker.css';
import '../styles/globals.css';

export default function MyApp({ Component, pageProps }: AppProps) {
  const publishableKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;

  // ClerkProvider requires a key; without it Next.js prerender (/404, routes) fails at build.
  // On Vercel, add NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY to Production (and Preview) so builds and runtime work.
  if (!publishableKey) {
    return <Component {...pageProps} />;
  }

  return (
    <ClerkProvider {...pageProps} publishableKey={publishableKey}>
      <Component {...pageProps} />
    </ClerkProvider>
  );
}
