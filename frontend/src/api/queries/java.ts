import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

export type JavaOverview = components["schemas"]["JavaOverview"];
export type ManagedRuntime = components["schemas"]["ManagedRuntimeResponse"];
export type AvailableJava = components["schemas"]["AvailableJava"];
export type DetectedJava = components["schemas"]["DetectedJavaResponse"];
export type InstallJob = components["schemas"]["InstallJobResponse"];
export type JavaRequirement = components["schemas"]["JavaRequirement"];

const JAVA_KEY = ["java"] as const;
export const INSTALL_REFRESH_MS = 1_000;
const FINISHED_PHASES: ReadonlySet<InstallJob["phase"]> = new Set(["done", "failed", "cancelled"]);

/** True once an installation (Java or server files) has ended, well or not. */
export function isFinished(job: Pick<InstallJob, "phase">): boolean {
  return FINISHED_PHASES.has(job.phase);
}

export function useJava() {
  return useQuery({
    queryKey: JAVA_KEY,
    queryFn: ({ signal }) => getJson<JavaOverview>("/api/v1/java", signal),
  });
}

/** Installed runtimes changed: refresh everything that shows them. */
export function useJavaChanged() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: JAVA_KEY });
    void queryClient.invalidateQueries({ queryKey: ["catalog", "version"] });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

// Outside JAVA_KEY: refreshing the overview must not refetch the jobs.
const installKey = (jobId: string) => ["java-install", jobId] as const;

/** Polls one installation until it ends. */
export function useInstallJob(job: InstallJob) {
  return useQuery({
    queryKey: installKey(job.id),
    queryFn: ({ signal }) => getJson<InstallJob>(`/api/v1/java/installs/${job.id}`, signal),
    initialData: job,
    refetchInterval: (query) =>
      query.state.data && isFinished(query.state.data) ? false : INSTALL_REFRESH_MS,
  });
}

export function useStartJavaInstall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (major: number) => sendJson<InstallJob>("POST", "/api/v1/java/installs", { major }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: JAVA_KEY });
    },
  });
}

export function useCancelJavaInstall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => sendJson<InstallJob>("DELETE", `/api/v1/java/installs/${jobId}`),
    onSuccess: (job) => {
      queryClient.setQueryData(installKey(job.id), job);
    },
  });
}

/** Servers may run on the Java of the Linux packages, left where it is (ADR 0066). */
export function useSystemJava() {
  const changed = useJavaChanged();
  return useMutation({
    mutationFn: (major: number) => sendJson<ManagedRuntime>("POST", "/api/v1/java/system", { major }),
    onSuccess: changed,
  });
}

export function useRemoveJavaRuntime() {
  const changed = useJavaChanged();
  return useMutation({
    mutationFn: (runtimeId: string) => {
      const id = encodeURIComponent(runtimeId);
      return sendJson("DELETE", `/api/v1/java/runtimes/${id}?confirm=${id}`);
    },
    onSuccess: changed,
  });
}
