// Vite replaces this module with the Workers binding adapter in Workers builds.
export type ConsoleD1 = {
  prepare(sql: string): {
    bind(...values: (string | number | null)[]): ReturnType<ConsoleD1["prepare"]>;
    all<T>(): Promise<{ results: T[] }>;
    first<T>(): Promise<T | null>;
  };
};

export const d1 = (): ConsoleD1 | undefined => undefined;
