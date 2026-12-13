export default function Publications() {
  return (
    <div className="max-w-3xl">
      <h1 className="page">Publications</h1>
      <p className="sub">Not connected yet. The database tables exist (publications, researcher_publications), but no publication data has been loaded.</p>
      <div className="card text-sm">
        <p className="mb-2"><b>Planned for Stage 3:</b> link researchers to OpenAlex (CC0), Crossref and PubMed using ORCID, institution ROR IDs and name plus affiliation evidence. A match needs more than a similar name.</p>
        <p>Until then this page shows nothing. No counts are estimated.</p>
      </div>
    </div>
  );
}
