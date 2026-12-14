import type { QueryClient } from '@tanstack/react-query';

import { HeadContent, Scripts, createRootRouteWithContext } from '@tanstack/react-router';
import { lazy, Suspense } from 'react';

import ThemeScript from '@/components/theme/theme-script';
import { AuthProvider } from '@/providers/AuthProvider';
import { ThemeProvider } from '@/providers/theme-provider';

import TanStackQueryProvider from '../integrations/tanstack-query/root-provider';
import appCss from '../styles.css?url';

// Only in development: the import is statically dead in a production build,
// so the devtools packages never reach the shipped bundle.
const Devtools = import.meta.env.DEV
  ? lazy(() => import('../integrations/devtools/devtools'))
  : null;
interface MyRouterContext {
  queryClient: QueryClient;
}

export const Route = createRootRouteWithContext<MyRouterContext>()({
  head: () => ({
    meta: [
      {
        charSet: 'utf-8',
      },
      {
        name: 'viewport',
        content: 'width=device-width, initial-scale=1',
      },
      {
        title: 'MultAI',
      },
    ],
    links: [
      {
        rel: 'stylesheet',
        href: appCss,
      },
    ],
  }),
  shellComponent: RootDocument,
});

function RootDocument({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <ThemeScript />
        <HeadContent />
      </head>
      <body className="font-sans wrap-anywhere antialiased selection:bg-[rgba(79,184,178,0.24)]">
        <ThemeProvider defaultTheme="dark">
          <TanStackQueryProvider>
            <AuthProvider>{children}</AuthProvider>
            {Devtools ? (
              <Suspense>
                <Devtools />
              </Suspense>
            ) : null}
          </TanStackQueryProvider>
        </ThemeProvider>
        <Scripts />
      </body>
    </html>
  );
}
