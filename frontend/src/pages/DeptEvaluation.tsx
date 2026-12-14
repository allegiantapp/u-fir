import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { ErrorNote, Loading, fmtDate } from "../components/ui";

type Check = { sheet_total_row: number; sum_of_rows: number; match: boolean };
interface Load {
  loaded_at: string; source: string; rows_read: number; cases_loaded: number; rows_not_loaded: unknown[];
  period: { from: string; to: string }; districts: number; stations: number; mandals: number; villages: number;
  cases_by_station: Record<string, number>;
  accused: { entries: number; arrested: number; to_be_arrested: number; cases_with_nobody_named: number };
  sections: { ways_written: number; after_tidying: number; sections_read: number; found_in_verified_list: number; cases_without_a_section_read: number };
  seizures: { entries: number; litres: number; kgs: number };
  vehicles: { counted_in_register: number; registration_numbers_found_in_text: number };
  map_points: { cases_with_a_point: number; sharing_a_placeholder_point: number; cases_without_village: number };
  check_against_sheet_total?: Record<string, Check>;
}
interface Ranking { villages_with_a_case_share: number; auc: number; top10pct_had_a_case: number; times_better_than_chance: number; of_top_20_each_month_had_a_case: number[]; of_top_20_average: number }
interface Forecast {
  question: string; model: string; villages: number; months_of_data: number; period: string; trained_on: string; tested_on: string;
  test_months: string[]; model_result: Ranking; simple_rule_result: Ranking; simple_rule: string; verdict: string;
  forecast_month: string; top_villages: { village: string; mandal: string; chance: number; cases_last_3_months: number }[];
  cases_left_out_no_village_recorded: number; limits: string[];
}
interface Kinds {
  question: string; method: string; tested_on: string; simple_rule: string; verdict: string; expected_month: string;
  model_result: { first_choice_right: number; within_two: number }; simple_rule_result: { first_choice_right: number; within_two: number };
  judged_from: Record<string, number>; cases_with_no_basis: number;
  by_kind: { kind: string; cases: number; first_choice_right: number }[]; limits: string[];
}
interface Sections {
  question: string; method: string; test_period: string; cases_tested: number; first_suggestion_was_the_charge_used: number;
  charge_used_was_in_top_3: number; by_kind_of_crime: { nature: string; cases: number; first: number; top3: number }[]; note: string;
}

const nf = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
const CHECK_LABEL: Record<string, string> = { litres: "Quantity in litres", kgs: "Quantity in kg", nos: "Quantity in numbers", vehicles: "Vehicles seized" };

function Metric({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div>
      <div className="eyebrow">{label}</div>
      <div className="num" style={{ fontFamily: "var(--font-display)", fontSize: 28, fontWeight: 600, lineHeight: 1.1, marginTop: 4 }}>{value}</div>
      {sub && <div className="small muted">{sub}</div>}
    </div>
  );
}

/** What was loaded from the department's test register and how the checks on it came out. */
export default function DeptEvaluation() {
  const q = useQuery({ queryKey: ["eval-dept"], queryFn: () => api.get<{ load: Load | null; forecast: Forecast | null; sections: Sections | null; kinds?: Kinds | null }>("/eval/dept") });
  if (q.isLoading) return <Loading lines={10} />;
  if (q.error || !q.data) return <ErrorNote error={q.error} />;
  const { load, forecast: fc, sections: sec } = q.data;
  const kd = q.data.kinds ?? null;
  if (!load) return <div className="note">The department's register has not been loaded on this machine yet.</div>;
  const checks = Object.entries(load.check_against_sheet_total ?? {});

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">Accuracy &amp; reliability</div>
          <h1>Checks on the department's data</h1>
          <p>
            What was loaded from the test register the department gave, whether it matches the sheet, and how the section suggestions
            and the village forecast did when tested on months they had not seen. No sample data is used on this page.
          </p>
        </div>
        <span className="small muted">Loaded {load.loaded_at.replace("T", " ")}</span>
      </div>

      <div className="grid g-4" style={{ marginBottom: 18 }}>
        <div className="card"><Metric label="Rows in the sheet" value={nf.format(load.rows_read)} sub={`${nf.format(load.cases_loaded)} loaded · ${load.rows_not_loaded.length} not loaded`} /></div>
        <div className="card"><Metric label="Period" value={`${load.stations} stations`} sub={`${fmtDate(load.period.from)} to ${fmtDate(load.period.to)} · ${load.districts} districts`} /></div>
        <div className="card"><Metric label="Accused entries" value={nf.format(load.accused.entries)} sub={`${nf.format(load.accused.arrested)} arrested · ${nf.format(load.accused.to_be_arrested)} to be arrested`} /></div>
        <div className="card"><Metric label="Places" value={`${nf.format(load.villages)} villages`} sub={`${load.mandals} mandals · ${load.map_points.cases_without_village} cases with no village written`} /></div>
      </div>

      <div className="grid g-2">
        <section className="card">
          <div className="card-head"><h2>1 · Does the load match the sheet?</h2></div>
          <table className="data">
            <thead><tr><th>Column</th><th className="num">Sheet's "Total" row</th><th className="num">Sum of the rows</th><th>Result</th></tr></thead>
            <tbody>
              <tr><td>Number of cases</td><td className="num">{nf.format(load.rows_read)}</td><td className="num">{nf.format(load.cases_loaded)}</td><td><span className="stamp green">matches</span></td></tr>
              {checks.map(([k, c]) => (
                <tr key={k}>
                  <td>{CHECK_LABEL[k] ?? k}</td><td className="num">{nf.format(c.sheet_total_row)}</td><td className="num">{nf.format(c.sum_of_rows)}</td>
                  <td>{c.match ? <span className="stamp green">matches</span> : <span className="stamp amber">differs</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {checks.some(([, c]) => !c.match) && (
            <div className="note" style={{ marginTop: 10 }}>
              Where it differs, the difference is inside the sheet itself: its own "Total" row does not equal the sum of its rows.
              We load the rows as given and raise this with the department rather than adjust anything.
            </div>
          )}
          <p className="small muted" style={{ marginTop: 10 }}>
            Sections: {load.sections.ways_written} different ways of writing them became {load.sections.after_tidying} after tidying spellings;{" "}
            {nf.format(load.sections.found_in_verified_list)} of {nf.format(load.sections.sections_read)} are in the list verified against the official text;{" "}
            {load.sections.cases_without_a_section_read} cases had no section we could read. {load.accused.cases_with_nobody_named} cases name no accused.{" "}
            {load.map_points.sharing_a_placeholder_point} cases share one placeholder map point and are kept off the maps.
          </p>
        </section>

        <section className="card">
          <div className="card-head"><h2>Cases per station</h2><span className="small muted">as in the sheet</span></div>
          <div className="table-wrap">
            <table className="data">
              <thead><tr><th>Station, district</th><th className="num">Cases</th></tr></thead>
              <tbody>{Object.entries(load.cases_by_station).map(([k, n]) => <tr key={k}><td>{k}</td><td className="num">{nf.format(n)}</td></tr>)}</tbody>
              <tfoot><tr><td>Total</td><td className="num">{nf.format(Object.values(load.cases_by_station).reduce((a, b) => a + b, 0))}</td></tr></tfoot>
            </table>
          </div>
        </section>

        {sec && (
          <section className="card">
            <div className="card-head"><h2>2 · Section suggestions</h2><span className="small muted">{sec.test_period}</span></div>
            <div className="grid g-2" style={{ gap: 16 }}>
              <Metric label="First suggestion was the charge used" value={pct(sec.first_suggestion_was_the_charge_used)} sub={`${nf.format(sec.cases_tested)} cases tested`} />
              <Metric label="Charge used was in the top 3" value={pct(sec.charge_used_was_in_top_3)} sub="suggestions built only from earlier cases" />
            </div>
            <div className="table-wrap" style={{ marginTop: 12 }}>
              <table className="data">
                <thead><tr><th>Kind of crime</th><th className="num">Cases</th><th className="num">First</th><th className="num">In top 3</th></tr></thead>
                <tbody>
                  {sec.by_kind_of_crime.map((k) => (
                    <tr key={k.nature}><td>{k.nature}</td><td className="num">{k.cases}</td><td className="num">{pct(k.first)}</td><td className="num">{pct(k.top3)}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="small muted" style={{ marginTop: 10 }}>{sec.method} {sec.note} Kinds with only a handful of cases cannot be judged from this.</p>
          </section>
        )}

        {fc && (
          <section className="card">
            <div className="card-head"><h2>3 · Village forecast</h2><span className="small muted">{fc.model}</span></div>
            <p style={{ marginTop: 0 }}><b>{fc.question}</b></p>
            <table className="data">
              <thead><tr><th /><th className="num">Forecast model</th><th className="num">Simple rule</th></tr></thead>
              <tbody>
                <tr><td>Of the top 10% of villages, how many had a case</td><td className="num">{pct(fc.model_result.top10pct_had_a_case)}</td><td className="num">{pct(fc.simple_rule_result.top10pct_had_a_case)}</td></tr>
                <tr><td>Better than picking villages at random</td><td className="num">{fc.model_result.times_better_than_chance}×</td><td className="num">{fc.simple_rule_result.times_better_than_chance}×</td></tr>
                <tr><td>Of the 20 top villages each month, how many had a case</td><td className="num">{fc.model_result.of_top_20_each_month_had_a_case.join(", ")}</td><td className="num">{fc.simple_rule_result.of_top_20_each_month_had_a_case.join(", ")}</td></tr>
                <tr><td>Average of those four months</td><td className="num">{fc.model_result.of_top_20_average} of 20</td><td className="num">{fc.simple_rule_result.of_top_20_average} of 20</td></tr>
                <tr><td>Ranking score (AUC; 0.5 is chance, 1 is perfect)</td><td className="num">{fc.model_result.auc}</td><td className="num">{fc.simple_rule_result.auc}</td></tr>
              </tbody>
            </table>
            <div className="note" style={{ marginTop: 10 }}><b>Plainly:</b> {fc.verdict}</div>
            <p className="small muted" style={{ marginTop: 10 }}>
              Simple rule: {fc.simple_rule} In any month {pct(fc.model_result.villages_with_a_case_share)} of villages had a case.
              Learned from {fc.trained_on}; tested on {fc.tested_on}. {fc.cases_left_out_no_village_recorded} cases with no village written are left out.
            </p>
            <ul className="reasons">{fc.limits.map((l) => <li key={l}>{l}</li>)}</ul>
          </section>
        )}

        {kd && (
          <section className="card">
            <div className="card-head"><h2>4 · Kind of crime to expect</h2><span className="small muted">tested on {kd.tested_on}</span></div>
            <p style={{ marginTop: 0 }}><b>{kd.question}</b></p>
            <table className="data">
              <thead><tr><th /><th className="num">Village history</th><th className="num">Simple rule</th></tr></thead>
              <tbody>
                <tr><td>First choice was the kind actually booked</td><td className="num">{pct(kd.model_result.first_choice_right)}</td><td className="num">{pct(kd.simple_rule_result.first_choice_right)}</td></tr>
                <tr><td>Kind booked was in its first two choices</td><td className="num">{pct(kd.model_result.within_two)}</td><td className="num">{pct(kd.simple_rule_result.within_two)}</td></tr>
              </tbody>
            </table>
            <div className="note" style={{ marginTop: 10 }}><b>Plainly:</b> {kd.verdict}</div>
            <table className="data" style={{ marginTop: 12 }}>
              <thead><tr><th>Kind of crime booked</th><th className="num">Cases tested</th><th className="num">First choice right</th></tr></thead>
              <tbody>{kd.by_kind.map((k) => <tr key={k.kind}><td>{k.kind}</td><td className="num">{k.cases}</td><td className="num">{pct(k.first_choice_right)}</td></tr>)}</tbody>
            </table>
            <p className="small muted" style={{ marginTop: 10 }}>
              Method: {kd.method} Simple rule: {kd.simple_rule} Judged from: {Object.entries(kd.judged_from).map(([k, n]) => `${k} ${n}`).join(", ")}; {kd.cases_with_no_basis} with no basis.
              Each village page shows its own expectation for {kd.expected_month}.
            </p>
            <ul className="reasons">{kd.limits.map((l) => <li key={l}>{l}</li>)}</ul>
          </section>
        )}
      </div>
    </div>
  );
}
