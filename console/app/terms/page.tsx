import Alert from "@mui/material/Alert";
import { facetAvailable } from "../../lib/consumer";
import { projects, terms } from "../../lib/corpus";
import { TermsClient } from "./TermsClient";

export default function Page() {
  if (!facetAvailable("terms")) return <Alert severity="info">The consumer adapter does not supply terms.</Alert>;
  return <TermsClient corpusTerms={terms()} projects={projects()} />;
}
