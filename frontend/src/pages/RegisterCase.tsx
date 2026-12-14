import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, qs, type ChargeSuggestion, type Prefill } from "../api";
import { useAuth } from "../auth";
import { Icon } from "../components/Icon";
import { ErrorNote, Loading } from "../components/ui";

interface Options {
  dataset: "dept" | "sample";
  stations: { id: string; name: string; district_id: string }[];
  natures: { id: string; label: string }[];
  items: { id: string; label: string }[];
  units: string[];
  detected_by: string[];
  villages: { id: string; name: string; mandal: string; district_id: string }[];
  accused_statuses: { id: string; label: string }[];
  today: string;
}
interface AccusedForm {
  name: string; alias: string; father: string; age: string; gender: string; occupation: string; address: string;
  phone: string; status: string; arrested_on: string; arrested_time: string; arrested_place: string;
  relative: { name: string; relation: string; phone: string };
  // Further particulars asked for by the department's FIR form. All optional.
  dob: string; nationality: string; religion: string; caste: string; qualification: string; marks: string;
  door_no: string; street: string; locality: string; village: string; mandal: string; district: string; state: string;
  pin: string; email: string;
}
interface SeizureForm { item: string; quantity: string; unit: string; container: string; sample_ml: string }
interface VehicleForm { registration: string; kind: string; colour: string; owner: string; owner_address: string; value: string }
interface OfficerForm { name: string; rank: string; number: string; gender: string; mobile: string }
interface EntryForm {
  station_id: string; registered_on: string; nature: string; place_text: string; village_id: string; village_text: string;
  mandal_text: string; lat: string; lon: string; beat_no: string; occurrence_date: string; occurrence_time: string;
  occurrence_to: string; info_time: string; gd_entry_no: string; gd_time: string; info_type: string; detected_by: string;
  complainant: OfficerForm; io: OfficerForm;
  accused: AccusedForm[]; seizures: SeizureForm[]; vehicles: VehicleForm[]; witnesses: { name: string; address: string }[];
  property_value: string; value_liquor: string; value_vehicles: string; delay_reason: string; sections_text: string;
  facts: string; court: string; lab: string; sample: boolean;
}

const blankAccused = (): AccusedForm => ({
  name: "", alias: "", father: "", age: "", gender: "", occupation: "", address: "", phone: "", status: "arrested",
  arrested_on: "", arrested_time: "", arrested_place: "", relative: { name: "", relation: "", phone: "" },
  dob: "", nationality: "", religion: "", caste: "", qualification: "", marks: "", door_no: "", street: "", locality: "",
  village: "", mandal: "", district: "", state: "", pin: "", email: "",
});
const blankSeizure = (): SeizureForm => ({ item: "", quantity: "", unit: "L", container: "", sample_ml: "" });
const blankVehicle = (): VehicleForm => ({ registration: "", kind: "", colour: "", owner: "", owner_address: "", value: "" });
const blankOfficer = (): OfficerForm => ({ name: "", rank: "", number: "", gender: "", mobile: "" });
/** The optional particulars of an accused that are tucked under "More particulars". */
const MORE_KEYS = ["dob", "nationality", "religion", "caste", "qualification", "marks", "door_no", "street", "locality",
  "village", "mandal", "district", "state", "pin", "email"] as const;
const blank = (today: string, station: string): EntryForm => ({
  station_id: station, registered_on: today, nature: "", place_text: "", village_id: "", village_text: "", mandal_text: "",
  lat: "", lon: "", beat_no: "", occurrence_date: "", occurrence_time: "", occurrence_to: "", info_time: "", gd_entry_no: "",
  gd_time: "", info_type: "", detected_by: "", complainant: blankOfficer(), io: blankOfficer(),
  accused: [blankAccused()], seizures: [blankSeizure()], vehicles: [], witnesses: [], property_value: "", value_liquor: "",
  value_vehicles: "", delay_reason: "", sections_text: "", facts: "", court: "", lab: "", sample: false,
});

const str = (v: unknown) => (v === null || v === undefined ? "" : String(v));
/** What the server stored (nulls, numbers) back into the text the form fields hold. */
const officer = (o: Record<string, any> | null | undefined): OfficerForm =>
  ({ name: str(o?.name), rank: str(o?.rank), number: str(o?.number), gender: str(o?.gender), mobile: str(o?.mobile) });
function fromServer(f: Record<string, any>, today: string): EntryForm {
  const b = blank(today, str(f.station_id));
  return {
    ...b,
    ...Object.fromEntries(Object.keys(b).filter((k) => typeof (b as any)[k] === "string").map((k) => [k, str(f[k])])),
    sample: !!f.sample,
    complainant: officer(f.complainant),
    io: officer(f.io),
    accused: (f.accused ?? []).map((a: Record<string, any>) => ({
      ...blankAccused(),
      ...Object.fromEntries(Object.keys(blankAccused()).filter((k) => k !== "relative").map((k) => [k, str(a[k])])),
      status: a.status ?? "arrested",
      relative: { name: str(a.relative?.name), relation: str(a.relative?.relation), phone: str(a.relative?.phone) },
    })),
    seizures: (f.seizures ?? []).map((s: Record<string, any>) => ({
      item: str(s.item), quantity: str(s.quantity), unit: s.unit ?? "L", container: str(s.container), sample_ml: str(s.sample_ml),
    })),
    vehicles: (f.vehicles ?? []).map((v: Record<string, any>) => ({
      registration: str(v.registration), kind: str(v.kind), colour: str(v.colour), owner: str(v.owner),
      owner_address: str(v.owner_address), value: str(v.value),
    })),
    witnesses: (f.witnesses ?? []).map((w: Record<string, any>) => ({ name: str(w.name), address: str(w.address) })),
  } as EntryForm;
}
const nul = (v: string) => (v.trim() === "" ? null : v.trim());
const nulAll = (o: object) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, nul(String(v))]));
function toServer(f: EntryForm) {
  return {
    ...f,
    station_id: nul(f.station_id), registered_on: nul(f.registered_on), village_id: nul(f.village_id),
    village_text: nul(f.village_text), mandal_text: nul(f.mandal_text),
    lat: f.lat.trim() ? Number(f.lat) : null, lon: f.lon.trim() ? Number(f.lon) : null,
    beat_no: nul(f.beat_no), occurrence_date: nul(f.occurrence_date), occurrence_time: nul(f.occurrence_time),
    occurrence_to: nul(f.occurrence_to), value_liquor: nul(f.value_liquor), value_vehicles: nul(f.value_vehicles),
    delay_reason: nul(f.delay_reason), lab: nul(f.lab),
    info_time: nul(f.info_time), gd_entry_no: nul(f.gd_entry_no), gd_time: nul(f.gd_time), info_type: nul(f.info_type),
    detected_by: nul(f.detected_by), property_value: nul(f.property_value), court: nul(f.court),
    complainant: f.complainant.name.trim() ? nulAll(f.complainant) : null,
    io: f.io.name.trim() ? nulAll(f.io) : null,
    accused: f.accused.filter((a) => a.name.trim()).map((a) => ({
      ...a, age: a.age.trim() ? Number(a.age) : null, alias: nul(a.alias), father: nul(a.father), gender: nul(a.gender),
      occupation: nul(a.occupation), address: nul(a.address), phone: nul(a.phone), arrested_on: nul(a.arrested_on),
      arrested_time: nul(a.arrested_time), arrested_place: nul(a.arrested_place),
      ...Object.fromEntries(MORE_KEYS.map((k) => [k, nul(a[k])])),
    })),
    seizures: f.seizures.filter((s) => s.item.trim() && Number(s.quantity) > 0).map((s) => ({
      ...s, quantity: Number(s.quantity), container: nul(s.container), sample_ml: Number(s.sample_ml) > 0 ? Number(s.sample_ml) : null,
    })),
    vehicles: f.vehicles.filter((v) => v.registration.trim()).map((v) => nulAll(v)),
    witnesses: f.witnesses.filter((w) => w.name.trim()).map((w) => ({ name: w.name.trim(), address: nul(w.address) })),
  };
}

function Field({ label, hint, className, children }: { label: string; hint?: string; className?: string; children: React.ReactNode }) {
  return (
    <label className={`field ${className ?? ""}`}>
      <span>{label}{hint && <i> ({hint})</i>}</span>
      {children}
    </label>
  );
}

export default function RegisterCase() {
  const { id } = useParams();
  const editing = !!id;
  const { user, can } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const opts = useQuery({ queryKey: ["register-options"], queryFn: () => api.get<Options>("/register/options"), enabled: can("register_case") });
  const existing = useQuery({
    queryKey: ["case-entry", id],
    queryFn: () => api.get<{ crime_no: string; entry_status: string; form: Record<string, unknown> }>(`/cases/${id}/entry`),
    enabled: editing,
  });
  const [f, setF] = useState<EntryForm | null>(null);
  const [villageBox, setVillageBox] = useState("");
  const location = useLocation();
  const fromPaper = (location.state as { prefill?: Prefill; scanName?: string | null } | null) ?? null;
  const [paper, setPaper] = useState<{ prefill: Prefill; scanName: string | null } | null>(null);

  useEffect(() => {
    if (f || !opts.data) return;
    if (editing) {
      if (existing.data) {
        const loaded = fromServer(existing.data.form, opts.data.today);
        setF(loaded);
        const v = opts.data.villages.find((x) => x.id === loaded.village_id);
        setVillageBox(v ? `${v.name}, ${v.mandal}` : loaded.village_text);
      }
    } else if (fromPaper?.prefill) {
      const loaded = fromServer(fromPaper.prefill.form, opts.data.today);
      setF(loaded);
      setPaper({ prefill: fromPaper.prefill, scanName: fromPaper.scanName ?? null });
      const v = opts.data.villages.find((x) => x.id === loaded.village_id);
      setVillageBox(v ? `${v.name}, ${v.mandal}` : loaded.village_text);
    } else {
      setF(blank(opts.data.today, user?.station_id ?? opts.data.stations[0]?.id ?? ""));
    }
  }, [opts.data, existing.data, editing, f, user, fromPaper]);

  const station = opts.data?.stations.find((s) => s.id === f?.station_id);
  const villages = useMemo(
    () => (opts.data?.villages ?? []).filter((v) => !station || v.district_id === station.district_id),
    [opts.data, station],
  );
  const sugg = useQuery({
    queryKey: ["register-suggest", f?.nature, f?.station_id],
    queryFn: () => api.get<ChargeSuggestion[]>(`/register/suggest${qs({ nature: f!.nature, station_id: f!.station_id })}`),
    enabled: !!f?.nature,
  });
  const sample = useMutation({
    mutationFn: () => api.get<Record<string, unknown>>("/register/sample"),
    onSuccess: (data) => {
      const loaded = fromServer(data, opts.data!.today);
      setF(loaded);
      const v = opts.data!.villages.find((x) => x.id === loaded.village_id);
      setVillageBox(v ? `${v.name}, ${v.mandal}` : "");
    },
  });
  const save = useMutation({
    mutationFn: async () => {
      const scanId = paper?.prefill.form.scan_id;
      const scanIds = paper?.prefill.form.scan_ids;
      const body = { ...toServer(f!), scan_id: !editing && typeof scanId === "string" ? scanId : null,
        scan_ids: !editing && Array.isArray(scanIds) ? scanIds : [] };
      const caseId = editing ? Number(id) : (await api.post<{ case_id: number }>("/cases", body)).case_id;
      if (editing) await api.put(`/cases/${id}`, body);
      await api.post(`/cases/${caseId}/pack`);
      return caseId;
    },
    onSuccess: (caseId) => {
      qc.invalidateQueries();
      nav(`/cases/${caseId}`);
    },
  });

  if (!can("register_case")) return <div className="note">Your role cannot register a case. Station House Officers and district officers can.</div>;
  if (opts.isLoading || !f) return opts.error || existing.error ? <ErrorNote error={opts.error ?? existing.error} /> : <Loading lines={10} />;
  const o = opts.data!;
  const set = <K extends keyof EntryForm>(k: K, v: EntryForm[K]) => setF((p) => (p ? { ...p, [k]: v } : p));
  const setAccused = (i: number, patch: Partial<AccusedForm>) => set("accused", f.accused.map((a, j) => (j === i ? { ...a, ...patch } : a)));
  const setSeizure = (i: number, patch: Partial<SeizureForm>) => set("seizures", f.seizures.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const setVehicle = (i: number, patch: Partial<VehicleForm>) => set("vehicles", f.vehicles.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const setWitness = (i: number, patch: Partial<{ name: string; address: string }>) => set("witnesses", f.witnesses.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const pickVillage = (text: string) => {
    setVillageBox(text);
    const hit = villages.find((v) => `${v.name}, ${v.mandal}`.toLowerCase() === text.trim().toLowerCase());
    if (hit) setF((p) => (p ? { ...p, village_id: hit.id, village_text: "", mandal_text: "" } : p));
    else setF((p) => (p ? { ...p, village_id: "", village_text: text.split(",")[0].trim(), mandal_text: text.split(",")[1]?.trim() ?? p.mandal_text } : p));
  };
  const addCharge = (s: ChargeSuggestion) => {
    if (s.kind === "charge") set("sections_text", s.charge);
    else set("sections_text", f.sections_text.includes(s.charge) ? f.sections_text : [f.sections_text.trim(), s.charge].filter(Boolean).join(" & "));
  };
  const dept = o.dataset === "dept";

  return (
    <div className="rise">
      <div className="page-head">
        <div>
          <div className="eyebrow">{editing ? `Editing Cr.No. ${existing.data?.crime_no}` : "New case"}</div>
          <h1>{editing ? "Edit the case entry" : "Register a case"}</h1>
          <p>
            Enter the case once. u-FIR gives it the next crime number of the station, suggests the sections, and prepares the FIR
            and the documents that go with it. Nothing is final until you finalise the FIR.
          </p>
        </div>
        {!editing && (
          <button className="btn" onClick={() => sample.mutate()} disabled={sample.isPending} title="Fills the form with made-up values, marked as sample">
            <Icon name="sparkle" />{sample.isPending ? "Filling…" : "Fill a sample case"}
          </button>
        )}
      </div>
      {f.sample && (
        <div className="note" style={{ marginBottom: 14 }}>
          <b>Sample entry.</b> These values are made up to show the form. The case and every document from it will be marked
          "Sample", and it is never counted with the department's register.{" "}
          <button className="btn ghost sm" onClick={() => set("sample", false)}>This is a real case: remove the mark</button>
        </div>
      )}
      {sample.error && <ErrorNote error={sample.error} />}
      {paper && (
        <div className="note warn" style={{ marginBottom: 14 }}>
          <div className="warn-head">Filled from a {paper.scanName ? "scanned paper" : "read FIR"}: check every field</div>
          {paper.scanName && <>The text was read by machine from <b>{paper.scanName}</b>, which will be attached to the case. </>}
          Filled: {paper.prefill.filled.join("; ")}.
          {paper.prefill.check.length > 0 && (
            <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>{paper.prefill.check.map((c) => <li key={c}>{c}</li>)}</ul>
          )}
        </div>
      )}

      <div className="grid g-main">
        <div className="stack">
          <section className="card">
            <div className="card-head"><h2><span className="step-no">1</span>The case</h2></div>
            <div className="form-grid">
              {o.stations.length > 1 && !editing ? (
                <Field label="Station">
                  <select className="input" value={f.station_id} onChange={(e) => set("station_id", e.target.value)}>
                    {o.stations.map((s) => <option key={s.id} value={s.id}>{s.name.replace("Prohibition & Excise Station, ", "")}</option>)}
                  </select>
                </Field>
              ) : (
                <Field label="Station"><input className="input" value={station?.name.replace("Prohibition & Excise Station, ", "") ?? ""} readOnly /></Field>
              )}
              <Field label="Date of registration"><input className="input" type="date" value={f.registered_on} max={o.today} onChange={(e) => set("registered_on", e.target.value)} disabled={editing} /></Field>
              <Field label="Crime number"><input className="input" value={editing ? existing.data?.crime_no ?? "" : "given on saving"} readOnly /></Field>
              <Field label="Kind of crime" className="span2">
                <select className="input" value={f.nature} onChange={(e) => set("nature", e.target.value)}>
                  <option value="">Choose…</option>
                  {o.natures.map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}
                </select>
              </Field>
              <Field label="Detected by" hint="optional">
                <input className="input" list="detected-list" value={f.detected_by} onChange={(e) => set("detected_by", e.target.value)} />
                <datalist id="detected-list">{o.detected_by.map((d) => <option key={d} value={d} />)}</datalist>
              </Field>
            </div>
          </section>

          <section className="card">
            <div className="card-head"><h2><span className="step-no">2</span>When and where</h2></div>
            <div className="form-grid">
              <Field label="Date of offence" hint="dd-mm-yyyy"><input className="input" value={f.occurrence_date} onChange={(e) => set("occurrence_date", e.target.value)} placeholder="same as registration" /></Field>
              <Field label="Time of offence"><input className="input" value={f.occurrence_time} onChange={(e) => set("occurrence_time", e.target.value)} placeholder="06:30 hrs" /></Field>
              <Field label="Offence continued up to" hint="optional"><input className="input" value={f.occurrence_to} onChange={(e) => set("occurrence_to", e.target.value)} placeholder="date and time, if over a period" /></Field>
              <Field label="Information received at"><input className="input" value={f.info_time} onChange={(e) => set("info_time", e.target.value)} placeholder="08:00 hrs" /></Field>
              <Field label="General Diary entry no."><input className="input" value={f.gd_entry_no} onChange={(e) => set("gd_entry_no", e.target.value)} /></Field>
              <Field label="General Diary time"><input className="input" value={f.gd_time} onChange={(e) => set("gd_time", e.target.value)} /></Field>
              <Field label="Type of information">
                <select className="input" value={f.info_type} onChange={(e) => set("info_type", e.target.value)}>
                  <option value="">Not stated</option><option>Written</option><option>Oral</option>
                </select>
              </Field>
              <Field label="Place of offence" hint="door no., locality, landmark" className="span2">
                <input className="input" value={f.place_text} onChange={(e) => set("place_text", e.target.value)} />
              </Field>
              <Field label="Beat no." hint="optional"><input className="input" value={f.beat_no} onChange={(e) => set("beat_no", e.target.value)} /></Field>
              <Field label="Village, mandal" className="span2">
                <input className="input" list="village-list" value={villageBox} onChange={(e) => pickVillage(e.target.value)} placeholder="Start typing the village name" />
                <datalist id="village-list">{villages.slice(0, 1500).map((v) => <option key={v.id} value={`${v.name}, ${v.mandal}`} />)}</datalist>
              </Field>
              <div className="field">
                <span>&nbsp;</span>
                <div className="small muted" style={{ paddingTop: 8 }}>
                  {f.village_id ? "✓ Village found in the records" : villageBox ? "New place: kept as typed (write it as Village, Mandal)" : ""}
                </div>
              </div>
              <Field label="Latitude" hint="optional"><input className="input" inputMode="decimal" value={f.lat} onChange={(e) => set("lat", e.target.value)} /></Field>
              <Field label="Longitude" hint="optional"><input className="input" inputMode="decimal" value={f.lon} onChange={(e) => set("lon", e.target.value)} /></Field>
              <Field label="Reason for delay in reporting" hint="if any" className="span2"><input className="input" value={f.delay_reason} onChange={(e) => set("delay_reason", e.target.value)} /></Field>
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <h2><span className="step-no">3</span>Accused</h2>
              <button className="btn sm" onClick={() => set("accused", [...f.accused, blankAccused()])}><Icon name="plus" />Add accused</button>
            </div>
            {f.accused.length === 0 && <div className="muted small">No accused named (unknown or absconding before identification).</div>}
            {f.accused.map((a, i) => (
              <div key={i} className="sub-card">
                <div className="spread" style={{ marginBottom: 8 }}>
                  <b><span className="accno">A{i + 1}</span></b>
                  <button className="btn ghost sm" onClick={() => set("accused", f.accused.filter((_, j) => j !== i))}>Remove</button>
                </div>
                <div className="form-grid">
                  <Field label="Name" className="span2"><input className="input" value={a.name} onChange={(e) => setAccused(i, { name: e.target.value })} /></Field>
                  <Field label="Also known as" hint="optional"><input className="input" value={a.alias} onChange={(e) => setAccused(i, { alias: e.target.value })} /></Field>
                  <Field label="Father's / husband's name"><input className="input" value={a.father} onChange={(e) => setAccused(i, { father: e.target.value })} /></Field>
                  <Field label="Age"><input className="input" inputMode="numeric" value={a.age} onChange={(e) => setAccused(i, { age: e.target.value })} /></Field>
                  <Field label="Sex">
                    <select className="input" value={a.gender} onChange={(e) => setAccused(i, { gender: e.target.value })}><option value="">—</option><option>Male</option><option>Female</option><option>Other</option></select>
                  </Field>
                  <Field label="Occupation"><input className="input" value={a.occupation} onChange={(e) => setAccused(i, { occupation: e.target.value })} /></Field>
                  <Field label="Phone" hint="optional"><input className="input" inputMode="tel" value={a.phone} onChange={(e) => setAccused(i, { phone: e.target.value })} /></Field>
                  <Field label="Address" hint="door no., village, mandal" className="span2"><input className="input" value={a.address} onChange={(e) => setAccused(i, { address: e.target.value })} /></Field>
                  <Field label="Status">
                    <select className="input" value={a.status} onChange={(e) => setAccused(i, { status: e.target.value })}>
                      {o.accused_statuses.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                    </select>
                  </Field>
                  {a.status === "arrested" && (
                    <>
                      <Field label="Arrested on" hint="dd-mm-yyyy"><input className="input" value={a.arrested_on} onChange={(e) => setAccused(i, { arrested_on: e.target.value })} /></Field>
                      <Field label="Time of arrest"><input className="input" value={a.arrested_time} onChange={(e) => setAccused(i, { arrested_time: e.target.value })} /></Field>
                      <Field label="Place of arrest"><input className="input" value={a.arrested_place} onChange={(e) => setAccused(i, { arrested_place: e.target.value })} /></Field>
                      <Field label="Relative / friend to be informed"><input className="input" value={a.relative.name} onChange={(e) => setAccused(i, { relative: { ...a.relative, name: e.target.value } })} /></Field>
                      <Field label="Relationship"><input className="input" value={a.relative.relation} onChange={(e) => setAccused(i, { relative: { ...a.relative, relation: e.target.value } })} /></Field>
                      <Field label="Their phone"><input className="input" inputMode="tel" value={a.relative.phone} onChange={(e) => setAccused(i, { relative: { ...a.relative, phone: e.target.value } })} /></Field>
                    </>
                  )}
                </div>
                <details className="more" open={MORE_KEYS.some((k) => a[k].trim() !== "") || undefined}>
                  <summary>More particulars for the FIR form <i>(optional)</i></summary>
                  <div className="form-grid">
                    <Field label="Date of birth" hint="dd-mm-yyyy"><input className="input" value={a.dob} onChange={(e) => setAccused(i, { dob: e.target.value })} /></Field>
                    <Field label="Nationality"><input className="input" value={a.nationality} onChange={(e) => setAccused(i, { nationality: e.target.value })} placeholder="Indian" /></Field>
                    <Field label="Religion"><input className="input" value={a.religion} onChange={(e) => setAccused(i, { religion: e.target.value })} /></Field>
                    <Field label="Caste"><input className="input" value={a.caste} onChange={(e) => setAccused(i, { caste: e.target.value })} /></Field>
                    <Field label="Qualification"><input className="input" value={a.qualification} onChange={(e) => setAccused(i, { qualification: e.target.value })} /></Field>
                    <Field label="Identification marks" className="span2"><input className="input" value={a.marks} onChange={(e) => setAccused(i, { marks: e.target.value })} /></Field>
                    <Field label="Door / flat no."><input className="input" value={a.door_no} onChange={(e) => setAccused(i, { door_no: e.target.value })} /></Field>
                    <Field label="Street"><input className="input" value={a.street} onChange={(e) => setAccused(i, { street: e.target.value })} /></Field>
                    <Field label="Locality"><input className="input" value={a.locality} onChange={(e) => setAccused(i, { locality: e.target.value })} /></Field>
                    <Field label="Village"><input className="input" value={a.village} onChange={(e) => setAccused(i, { village: e.target.value })} /></Field>
                    <Field label="Mandal"><input className="input" value={a.mandal} onChange={(e) => setAccused(i, { mandal: e.target.value })} /></Field>
                    <Field label="District"><input className="input" value={a.district} onChange={(e) => setAccused(i, { district: e.target.value })} /></Field>
                    <Field label="State"><input className="input" value={a.state} onChange={(e) => setAccused(i, { state: e.target.value })} placeholder="Andhra Pradesh" /></Field>
                    <Field label="PIN code"><input className="input" inputMode="numeric" value={a.pin} onChange={(e) => setAccused(i, { pin: e.target.value })} /></Field>
                    <Field label="E-mail"><input className="input" inputMode="email" value={a.email} onChange={(e) => setAccused(i, { email: e.target.value })} /></Field>
                  </div>
                </details>
              </div>
            ))}
            <div className="small muted" style={{ marginTop: 8 }}>
              The department's FIR form asks for the particulars under "More particulars". Whatever is left empty is printed as a blank
              for the officer to write by hand; u-FIR never fills it in by guessing.
            </div>
          </section>

          <section className="card">
            <div className="card-head">
              <h2><span className="step-no">4</span>Property seized</h2>
              <div className="row" style={{ gap: 6 }}>
                <button className="btn sm" onClick={() => set("seizures", [...f.seizures, blankSeizure()])}><Icon name="plus" />Item</button>
                <button className="btn sm" onClick={() => set("vehicles", [...f.vehicles, blankVehicle()])}><Icon name="car" />Vehicle</button>
              </div>
            </div>
            {f.seizures.map((s, i) => (
              <div key={i} className="sub-card">
                <div className="row" style={{ marginBottom: 8, flexWrap: "nowrap" }}>
                  <input className="input" style={{ flex: 3, minWidth: 0 }} list="item-list" value={s.item} placeholder="What was seized" aria-label="Item seized"
                    onChange={(e) => setSeizure(i, { item: e.target.value })} />
                  <input className="input" style={{ flex: 1, minWidth: 0 }} inputMode="decimal" value={s.quantity} placeholder="Quantity" aria-label="Quantity"
                    onChange={(e) => setSeizure(i, { quantity: e.target.value })} />
                  <select className="input" value={s.unit} aria-label="Unit" onChange={(e) => setSeizure(i, { unit: e.target.value })}>
                    {o.units.map((u) => <option key={u} value={u}>{u === "L" ? "litres" : u === "kg" ? "kg" : "numbers"}</option>)}
                  </select>
                  <button className="btn ghost sm" aria-label="Remove item" onClick={() => set("seizures", f.seizures.filter((_, j) => j !== i))}><Icon name="x" /></button>
                </div>
                <div className="form-grid">
                  <Field label="Kept in" hint="optional" className="span2"><input className="input" value={s.container} onChange={(e) => setSeizure(i, { container: e.target.value })} placeholder="two plastic cans" /></Field>
                  <Field label="Sample drawn, in ml" hint="optional"><input className="input" inputMode="decimal" value={s.sample_ml} onChange={(e) => setSeizure(i, { sample_ml: e.target.value })} placeholder="180" /></Field>
                </div>
              </div>
            ))}
            <datalist id="item-list">{o.items.map((x) => <option key={x.id} value={x.id} />)}</datalist>
            {f.vehicles.map((v, i) => (
              <div key={i} className="sub-card">
                <div className="row" style={{ marginBottom: 8, flexWrap: "nowrap" }}>
                  <input className="input mono" style={{ flex: 1, minWidth: 0 }} value={v.registration} placeholder="Vehicle number, e.g. AP 39 AB 1234" aria-label="Vehicle number"
                    onChange={(e) => setVehicle(i, { registration: e.target.value })} />
                  <button className="btn ghost sm" aria-label="Remove vehicle" onClick={() => set("vehicles", f.vehicles.filter((_, j) => j !== i))}><Icon name="x" /></button>
                </div>
                <div className="form-grid">
                  <Field label="Kind of vehicle"><input className="input" value={v.kind} onChange={(e) => setVehicle(i, { kind: e.target.value })} placeholder="motorcycle" /></Field>
                  <Field label="Colour"><input className="input" value={v.colour} onChange={(e) => setVehicle(i, { colour: e.target.value })} /></Field>
                  <Field label="Value"><input className="input" value={v.value} onChange={(e) => setVehicle(i, { value: e.target.value })} placeholder="Rs." /></Field>
                  <Field label="Owner"><input className="input" value={v.owner} onChange={(e) => setVehicle(i, { owner: e.target.value })} /></Field>
                  <Field label="Owner's address" className="span2"><input className="input" value={v.owner_address} onChange={(e) => setVehicle(i, { owner_address: e.target.value })} /></Field>
                </div>
              </div>
            ))}
            {f.vehicles.length > 0 && (
              <div className="small muted" style={{ margin: "8px 0" }}>A vehicle confiscation proposal to the Deputy Commissioner is prepared with the other documents.</div>
            )}
            <div className="form-grid" style={{ marginTop: 10 }}>
              <Field label="Value of liquor / substances" hint="optional"><input className="input" value={f.value_liquor} onChange={(e) => set("value_liquor", e.target.value)} placeholder="Rs." /></Field>
              <Field label="Value of vehicles" hint="optional"><input className="input" value={f.value_vehicles} onChange={(e) => set("value_vehicles", e.target.value)} placeholder="Rs." /></Field>
              <Field label="Total value of property" hint="optional"><input className="input" value={f.property_value} onChange={(e) => set("property_value", e.target.value)} placeholder="Rs." /></Field>
              <Field label="Chemical Examiner the sample goes to" hint="optional" className="span2"><input className="input" value={f.lab} onChange={(e) => set("lab", e.target.value)} placeholder="Regional Prohibition & Excise Laboratory, …" /></Field>
            </div>
          </section>

          <section className="card">
            <div className="card-head"><h2><span className="step-no">6</span>Facts and officers</h2></div>
            <div className="form-grid">
              <Field label="Facts of the case" hint="goes into the First Information Contents of the FIR" className="wide">
                <textarea className="input plain" rows={6} value={f.facts} onChange={(e) => set("facts", e.target.value)} />
              </Field>
              <Field label="Complainant / informant"><input className="input" value={f.complainant.name} onChange={(e) => set("complainant", { ...f.complainant, name: e.target.value })} /></Field>
              <Field label="Their rank"><input className="input" value={f.complainant.rank} onChange={(e) => set("complainant", { ...f.complainant, rank: e.target.value })} placeholder="P&E Sub-Inspector" /></Field>
              <Field label="Their mobile" hint="optional"><input className="input" inputMode="tel" value={f.complainant.mobile} onChange={(e) => set("complainant", { ...f.complainant, mobile: e.target.value })} /></Field>
              <Field label="Their sex" hint="optional">
                <select className="input" value={f.complainant.gender} onChange={(e) => set("complainant", { ...f.complainant, gender: e.target.value })}><option value="">—</option><option>Male</option><option>Female</option><option>Other</option></select>
              </Field>
              <Field label="Investigating officer"><input className="input" value={f.io.name} onChange={(e) => set("io", { ...f.io, name: e.target.value })} /></Field>
              <Field label="IO's rank"><input className="input" value={f.io.rank} onChange={(e) => set("io", { ...f.io, rank: e.target.value })} /></Field>
              <Field label="IO's number"><input className="input" value={f.io.number} onChange={(e) => set("io", { ...f.io, number: e.target.value })} /></Field>
              <Field label="Court" hint="for the remand report and charge sheet" className="span2"><input className="input" value={f.court} onChange={(e) => set("court", e.target.value)} /></Field>
            </div>
            <div className="spread" style={{ margin: "14px 0 8px" }}>
              <b className="small">Witnesses <span className="muted" style={{ fontWeight: 400 }}>(for the case diary and the charge sheet; optional)</span></b>
              <button className="btn sm" onClick={() => set("witnesses", [...f.witnesses, { name: "", address: "" }])}><Icon name="plus" />Witness</button>
            </div>
            {f.witnesses.map((w, i) => (
              <div key={i} className="row" style={{ marginBottom: 8, flexWrap: "nowrap" }}>
                <input className="input" style={{ flex: 2, minWidth: 0 }} value={w.name} placeholder="Name" aria-label="Witness name" onChange={(e) => setWitness(i, { name: e.target.value })} />
                <input className="input" style={{ flex: 3, minWidth: 0 }} value={w.address} placeholder="Address" aria-label="Witness address" onChange={(e) => setWitness(i, { address: e.target.value })} />
                <button className="btn ghost sm" aria-label="Remove witness" onClick={() => set("witnesses", f.witnesses.filter((_, j) => j !== i))}><Icon name="x" /></button>
              </div>
            ))}
          </section>
        </div>

        <div className="stack">
          <section className="card" style={{ position: "sticky", top: 12 }}>
            <div className="card-head"><h2><span className="step-no">5</span>Sections of law</h2></div>
            {!f.nature ? (
              <div className="muted small">Choose the kind of crime to see which sections earlier similar cases were charged under.</div>
            ) : sugg.isLoading ? <Loading lines={3} /> : sugg.error ? <ErrorNote error={sugg.error} /> : (sugg.data ?? []).length === 0 ? (
              <div className="muted small">No earlier case of this kind to go by. Write the sections below.</div>
            ) : (
              <>
                {sugg.data![0].consistency_note && <div className="note info" style={{ marginBottom: 10 }}>{sugg.data![0].consistency_note}</div>}
                {sugg.data!.map((s) => {
                  const on = s.kind === "charge" ? f.sections_text === s.charge : f.sections_text.includes(s.charge);
                  return (
                    <button key={s.charge} className={`pick ${on ? "on" : ""}`} onClick={() => addCharge(s)}>
                      <div className="spread" style={{ alignItems: "flex-start" }}>
                        <b>{s.charge}</b>
                        {on ? <span className="stamp green"><Icon name="check" />chosen</span> : <span className="small muted">{s.kind === "charge" ? "use" : "add"}</span>}
                      </div>
                      <div className="small muted" style={{ marginTop: 4 }}>{s.why}</div>
                      {s.station_share !== null && (
                        <div className="evidence-bar" style={{ marginTop: 6 }}><span>This station</span><span className="track"><b style={{ width: `${(s.station_share ?? 0) * 100}%` }} /></span><span className="num">{Math.round((s.station_share ?? 0) * 100)}%</span></div>
                      )}
                      {s.all_share !== null && (
                        <div className="evidence-bar"><span>All stations</span><span className="track"><b style={{ width: `${(s.all_share ?? 0) * 100}%` }} /></span><span className="num">{Math.round((s.all_share ?? 0) * 100)}%</span></div>
                      )}
                      <div className="small" style={{ marginTop: 6 }}>
                        {s.sections.map((x) => (
                          <div key={`${x.act_id}-${x.section}`}>
                            {x.verified ? "✓" : "?"} s.{x.section}: {x.title ?? (x.verified ? "" : "not in the verified list")}
                          </div>
                        ))}
                        {s.rules.map((r) => <div key={r} className="muted">+ {r}</div>)}
                      </div>
                    </button>
                  );
                })}
                <div className="small muted" style={{ marginTop: 8 }}>
                  From {dept ? "the department's own register" : "earlier cases in the sample data"}: what officers charged in earlier cases of this kind.
                  ✓ means the section is in the list verified against the official text. You decide.
                </div>
              </>
            )}
            <div className="divider" />
            <Field label="Sections for this case" hint="edit freely; name the Act">
              <textarea className="input plain" rows={3} value={f.sections_text} onChange={(e) => set("sections_text", e.target.value)} placeholder="7-B r/w 8-B of AP Prohibition Act, 1995" />
            </Field>
            <div className="divider" />
            {save.error && <div style={{ marginBottom: 10 }}><ErrorNote error={save.error} /></div>}
            <button className="btn primary" style={{ width: "100%", justifyContent: "center" }} disabled={save.isPending || !f.nature} onClick={() => save.mutate()}>
              <Icon name="doc" />{save.isPending ? "Saving and preparing documents…" : editing ? "Save changes and redo the documents" : "Save and generate the FIR and documents"}
            </button>
            <div className="small muted" style={{ marginTop: 8 }}>
              Saved as a draft. You will see the FIR next and can still change everything; the FIR is locked only when you finalise it.
              {editing && <> <Link to={`/cases/${id}`}>Back to the case without saving</Link></>}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
