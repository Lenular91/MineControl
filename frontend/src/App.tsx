import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter } from "react-router";
import { RouterProvider } from "react-router/dom";

import { AppShell } from "@/components/layout/AppShell";
import { VersionsPage } from "@/features/catalog/VersionsPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { JavaPage } from "@/features/java/JavaPage";
import { ServerPage } from "@/features/servers/ServerPage";
import { ServersPage } from "@/features/servers/ServersPage";
import { CreateServerPage } from "@/features/servers/create/CreateServerPage";
import { CreateModpackServerPage } from "@/features/servers/create/modpack/CreateModpackServerPage";
import { NotFoundPage } from "@/pages/NotFoundPage";

const queryClient = new QueryClient({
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
      { path: "servers/:serverId", element: <ServerPage /> },
      { path: "versions", element: <VersionsPage /> },
      { path: "java", element: <JavaPage /> },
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
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}
