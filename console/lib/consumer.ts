// Values supplied by next.config.mjs after verification. Direct environment
// references let Next freeze the same policy into the server and middleware.
export const CONSUMER_ID = process.env.SPEC_VERIFIED_CONSUMER_ID || "";
export const CONSUMER_READ_POINT = process.env.SPEC_VERIFIED_CONSUMER_READ_POINT || "";
export const CONSUMER_AUTHORING = process.env.SPEC_VERIFIED_CONSUMER_AUTHORING === "enabled";

export function consumerProvenance() {
  const verified = process.env.SPEC_VERIFIED_CONSUMER_PROVENANCE;
  return verified ? JSON.parse(verified) as {
    consumerId: string;
    sourceRevision: string;
    queriedInputSha256: string;
    adapterRevision: string;
    queryRevision: string;
    readPoint: string;
    unavailableFacets: string[];
    manifestSha256: string;
  } : null;
}

export function facetAvailable(facet: string): boolean {
  return !consumerProvenance()?.unavailableFacets.includes(facet);
}
