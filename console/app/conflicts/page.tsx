import Alert from "@mui/material/Alert";

import { facetAvailable } from "../../lib/consumer";
import { projects, rowsOf } from "../../lib/corpus";
import { ConflictsClient } from "./ConflictsClient";

// Pure corpus — no op touches conflicts, so there is nothing to overlay. The
// project list comes from the corpus rather than from the conflict rows, so a
// project with no conflicts is still selectable and still says so.
export default function Page() {
  if (!facetAvailable("conflicts")) return <Alert severity="info">The consumer adapter does not supply conflicts.</Alert>;
  return (
    <>
      {!facetAvailable("witness") ? (
        <Alert severity="info">Conflict witnesses are unavailable for this consumer.</Alert>
      ) : null}
      <ConflictsClient
        conflicts={rowsOf("conflicts")}
        witness={rowsOf("witness")}
        projects={projects()}
      />
    </>
  );
}
