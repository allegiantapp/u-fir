import { Link } from "react-router-dom";
import { PublicHeader } from "../components/PublicHeader";

// "Help & Guide": a short guide to the demo, readable before signing in.
const PAGES: { name: string; what: string; who: string }[] = [
  { name: "Dashboard", what: "Overview of cases in your jurisdiction.", who: "Everyone" },
  { name: "Register a case", what: "Enter a case once; u-FIR gives the crime number, suggests sections and drafts the FIR and documents.", who: "SHO, District Officer" },
  { name: "Cases", what: "Every case in your jurisdiction, with its file and documents.", who: "Everyone" },
  { name: "Search", what: "Find a case, person, vehicle or village.", who: "Everyone" },
  { name: "Reports", what: "Review-meeting tables and counts.", who: "SHO, District Officer, Commissioner's Office" },
  { name: "Read an FIR", what: "Read a scanned or photographed FIR into a draft. Handwritten or Telugu pages need the AI model.", who: "SHO, District Officer, Commissioner's Office" },
  { name: "Case papers", what: "Read all the papers of one case and get a case brief with checks.", who: "SHO, District Officer, Commissioner's Office" },
  { name: "Villages & forecast", what: "Each village's case history and where cases are likely next month.", who: "Everyone" },
  { name: "Hotspot map", what: "Cases on the map.", who: "Everyone" },
  { name: "Networks", what: "Accused who appear together across cases.", who: "Sample data only" },
  { name: "Risk", what: "Who is most likely to offend again, with the reasons.", who: "Sample data; SHO and above" },
  { name: "Assistant", what: "Ask questions about the cases in plain language.", who: "Everyone" },
  { name: "Review", what: "Check suggested identity matches and readings before they are accepted.", who: "Sample data; SHO and above" },
  { name: "Audit trail", what: "Who did what, and when.", who: "Commissioner's Office" },
  { name: "Evaluation", what: "How well matching and reading work, measured.", who: "Everyone" },
];

export default function Help() {
  return (
    <div className="lp">
      <PublicHeader back />
      <main className="lp-help-page">
        <h1>Help &amp; Guide</h1>
        <p className="lp-lede">u-FIR is a prototype for the Prohibition &amp; Excise Department. This page explains how to use the demo.</p>

        <section>
          <h2>1. Signing in</h2>
          <ol>
            <li>On the sign-in page, choose a data set: <b>Department test data</b> or <b>Sample data (made up)</b>.</li>
            <li>Click a role. The demo has no passwords; the pilot would use the department's single sign-on.</li>
            <li>To try another role or station, use <b>Choose another station or role</b>, or sign out from the menu inside the app.</li>
          </ol>
        </section>

        <section>
          <h2>2. The two data sets</h2>
          <p>
            <b>Department test data</b> is the department's own test register: 5,098 cases from 14 stations in East Godavari and
            Eluru, 1 Jan 2025 to 31 Oct 2026. It is loaded as given, so counts match the department's sheet. Names of accused
            are masked by the department, so identity matching, networks and risk are not shown for it.
          </p>
          <p>
            <b>Sample data</b> is made up, for three districts: Srikakulam, NTR and Chittoor. It shows what the test data cannot:
            the same accused found across differently spelled records, networks, and full case documents in English and Telugu.
          </p>
          <p>The two are never mixed. Every screen and every document says which one it is showing.</p>
        </section>

        <section>
          <h2>3. What each role can do</h2>
          <table className="lp-table">
            <tbody>
              <tr><th>SHO (Station House Officer)</th><td>Registers cases; drafts the FIR and documents; reads papers; reports for the station.</td></tr>
              <tr><th>Constable</th><td>Views the station's cases. Phone numbers are masked. Cannot register cases.</td></tr>
              <tr><th>District P&amp;E Officer</th><td>Whole district; reports; can register cases; reviews identity matches (sample data).</td></tr>
              <tr><th>Commissioner's Office (State)</th><td>All districts; reports; audit trail.</td></tr>
            </tbody>
          </table>
        </section>

        <section>
          <h2>4. Pages inside the app</h2>
          <table className="lp-table">
            <thead>
              <tr><th>Page</th><th>What it does</th><th>Who sees it</th></tr>
            </thead>
            <tbody>
              {PAGES.map((p) => (
                <tr key={p.name}><th>{p.name}</th><td>{p.what}</td><td className="lp-who">{p.who}</td></tr>
              ))}
            </tbody>
          </table>
        </section>

        <section>
          <h2>5. The AI model</h2>
          <p>
            Most of u-FIR works without any AI model. Where the AI model is used, such as reading handwritten or Telugu pages,
            its output is marked as AI-drafted and must be checked by an officer. The chip at the top of the app shows whether
            the model is on and how much of its spending limit is used.
          </p>
        </section>

        <p style={{ marginTop: 32 }}>
          <Link to="/login" className="lp-more">Back to sign in</Link>
        </p>
      </main>
    </div>
  );
}
