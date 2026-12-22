import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy } from "react";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";

import { ApiError } from "@/api/client";
import { REMOTE_SESSION_KEY } from "@/api/queries";
import { AppShell } from "@/components/layout/AppShell";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { RemoteGate } from "@/features/remote/RemoteGate";
import { NotFoundPage } from "@/pages/NotFoundPage";

const PreferencesPage = lazy(async () => ({
  default: (await import("@/features/preferences/PreferencesPage")).PreferencesPage,
}));
const VersionsPage = lazy(async () => ({
  default: (await import("@/features/catalog/VersionsPage")).VersionsPage,
}));
const JavaPage = lazy(async () => ({
  default: (await import("@/features/java/JavaPage")).JavaPage,
}));
const RemoteAccessPage = lazy(async () => ({
  default: (await import("@/features/remote/RemoteAccessPage")).RemoteAccessPage,
}));
const ServerPage = lazy(async () => ({
  default: (await import("@/features/servers/ServerPage")).ServerPage,
}));
const ServersPage = lazy(async () => ({
  default: (await import("@/features/servers/ServersPage")).ServersPage,
}));
const CreateServerPage = lazy(async () => ({
  default: (await import("@/features/servers/create/CreateServerPage")).CreateServerPage,
}));
const CreateModpackServerPage = lazy(async () => ({
  default: (await import("@/features/servers/create/modpack/CreateModpackServerPage")).CreateModpackServerPage,
}));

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
      { path: "servers/new/fallen-kingdom", element: <CreateServerPage kind="fallen-kingdom" /> },
      { path: "servers/new/minigames", element: <CreateServerPage kind="minigames" /> },
      { path: "servers/:serverId", element: <ServerPage /> },
      { path: "versions", element: <VersionsPage /> },
      { path: "java", element: <JavaPage /> },
      { path: "settings", element: <PreferencesPage /> },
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
