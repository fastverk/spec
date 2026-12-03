import { env } from "cloudflare:workers";

import type { ConsoleD1 } from "./d1-binding";

export const d1 = (): ConsoleD1 | undefined => env.SPEC_LOG as ConsoleD1 | undefined;
