import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";

import { ApiError } from "@/api/client";
import { REMOTE_SESSION_KEY } from "@/api/queries";
import { AppShell } from "@/components/layout/AppShell";
import { VersionsPage } from "@/features/catalog/VersionsPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { JavaPage } from "@/features/java/JavaPage";
import { RemoteAccessPage } from "@/features/remote/RemoteAccessPage";
import { RemoteGate } from "@/features/remote/RemoteGate";
import { ServerPage } from "@/features/servers/ServerPage";
import { ServersPage } from "@/features/servers/ServersPage";
import { CreateServerPage } from "@/features/servers/create/CreateServerPage";
import { CreateModpackServerPage } from "@/features/servers/create/modpack/CreateModpackServerPage";
import { NotFoundPage } from "@/pages/NotFoundPage";

const queryClient: QueryClient = new QueryClient({
  // A remote session that ended (expired, signed out elsewhere): back to the login page.
  queryCache: new QueryCache({
    onError: (error) => {
      if (error instanceof ApiError && error.code === "remote_login_required") {
        void queryClient.invalidateQueries({ queryKey: REMOTE_SESSION_KEY });
      }
    },
  }),
  defaultOptions: {
    queries: {
      retry: 1, // local backend: fail fast, polling retries on its own
      refetchOnWindowFocus: true,
    },
  },
});

const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "servers", element: <ServersPage /> },
      { path: "servers/new", element: <CreateServerPage /> },
      { path: "servers/new/modpack", element: <CreateModpackServerPage /> },
      { path: "servers/new/fallen-kingdom", element: <CreateServerPage fallenKingdom /> },
      { path: "servers/:serverId", element: <ServerPage /> },
      { path: "versions", element: <VersionsPage /> },
      { path: "java", element: <JavaPage /> },
      { path: "remote", element: <RemoteAccessPage /> },
      // The design reference exists in development only: left out of the build.
      ...(import.meta.env.DEV
        ? [
            {
              path: "design",
              lazy: async () => ({ Component: (await import("@/pages/DesignPage")).DesignPage }),
            },
          ]
        : []),
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RemoteGate>
        <RouterProvider router={router} />
      </RemoteGate>
    </QueryClientProvider>
  );
}
