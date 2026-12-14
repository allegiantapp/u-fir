import { useEffect, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type User } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, Loading } from "../components/ui";
import { PublicHeader } from "../components/PublicHeader";
import { Bars, Building, Cap, Chevron, Database, DocFir, DocPlus, Docs, LogoMark, Person, Pillars } from "../components/LoginIcons";

// In the account list the role is the column heading, so show only the station ("SHO, Palasa" -> "Palasa").
const short = (u: User) => (u.role === "station_officer" || u.role === "constable" ? u.full_name.replace(/^[^,]*,\s*/, "") : u.full_name);
const ROLE_ICON: Record<string, ReactNode> = {
  station_officer: <Cap />,
  constable: <Person />,
  district_officer: <Building />,
  state_admin: <Pillars />,
};

const FEATURES: { icon: ReactNode; title: string; text: string }[] = [
  { icon: <DocPlus />, title: "Case Registration", text: "Capture case details and initial information" },
  { icon: <DocFir />, title: "Automatic FIR", text: "Generate FIR with relevant sections" },
  { icon: <Docs />, title: "Investigation Documents", text: "Create case diary, remand report, arrest card and more" },
  { icon: <Bars />, title: "Case Intelligence", text: "Track progress, find patterns and get actionable insights" },
];

// The two data sets are held apart. An account belongs to one of them.
type DataSet = {
  id: "dept" | "sample";
  title: ReactNode;
  facts: string[];
  pill: string;
  quick: string[];
  help: Record<string, string>;
};

const SETS: DataSet[] = [
  {
    id: "dept",
    title: "Department test data",
    facts: ["5,098 cases", "14 stations", "East Godavari & Eluru"],
    pill: "Department Dataset",
    quick: ["sho_eg02", "pc_eg02", "dpeo_eg", "commissioner_dept"],
    help: {
      station_officer: "Registers cases, FIR and reports",
      constable: "Views station cases; masked data",
      district_officer: "Whole district; reports",
      state_admin: "All districts; reports; audit trail",
    },
  },
  {
    id: "sample",
    title: (
      <>
        Sample data <small>(made up)</small>
      </>
    ),
    facts: ["Demonstration data from three districts (Srikakulam, NTR and Chittoor)"],
    pill: "Fictional Dataset",
    quick: ["sho_skl01", "pc_skl01", "dpeo_skl", "commissioner"],
    help: {
      station_officer: "Registers cases, FIR and reports",
      constable: "Views station cases; masked data",
      district_officer: "Whole district; reports; identity matches",
      state_admin: "All districts; reports; audit trail",
    },
  },
];

export default function Login() {
  const users = useQuery({ queryKey: ["demo-users"], queryFn: () => api.get<User[]>("/auth/users") });
  const { login } = useAuth();
  const nav = useNavigate();
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [open, setOpen] = useState<string | null>(null);

  const go = async (u: string) => {
    setBusy(u);
    try {
      await login(u);
      nav("/");
    } catch (e) {
      setErr(e);
      setBusy(null);
    }
  };

  const all = users.data ?? [];
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(null);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const sets = SETS.map((s) => ({ ...s, users: all.filter((u) => (u.dataset?.id ?? "sample") === s.id) })).filter((s) => s.users.length > 0);

  const openSet = sets.find((s) => s.id === open);

  return (
    <div className="lp lp-login">
      <PublicHeader />
      <main className="lp-main">
        <section className="lp-intro">
          <div className="lp-logo">
            <LogoMark />
            <span className="lp-wordmark">
              <em>u</em>-FIR
            </span>
          </div>
          <div className="lp-rule" aria-hidden />
          <h1>
            Register the case once.
            <br />
            <span>Everything else follows.</span>
          </h1>
          <p className="lp-lede">
            A unified platform to register cases, generate FIRs, create investigation documents and analyse case records.
          </p>
          <div className="lp-features">
            {FEATURES.map((f) => (
              <div key={f.title} className="lp-feature">
                <div className="lp-feature-icon">{f.icon}</div>
                <div>
                  <b>{f.title}</b>
                  <span>{f.text}</span>
                </div>
              </div>
            ))}
          </div>
          <img className="lp-landscape" src="/login-landscape.svg" alt="" aria-hidden />
        </section>

        <section className="lp-card">
          <h2>Sign in as a demo officer</h2>
          <p className="lp-sub">Choose a dataset and select your role based on jurisdiction and permissions.</p>
          {users.isLoading && <Loading />}
          {users.error && <ErrorNote error={users.error} />}
          {!!err && <ErrorNote error={err} />}

          {sets.map((set) => (
            <div key={set.id} className={"lp-set " + set.id}>
              <div className="lp-set-head">
                <div className="lp-db">
                  <Database />
                </div>
                <div className="lp-set-title">
                  <h3>{set.title}</h3>
                  <div className="lp-facts">
                    {set.facts.map((f, i) => (
                      <span key={i}>{f}</span>
                    ))}
                  </div>
                </div>
                <span className="lp-pill">{set.pill}</span>
              </div>

              <div className="lp-roles">
                {set.quick.map((name) => {
                  const u = set.users.find((x) => x.username === name);
                  return u ? (
                    <button key={name} className="lp-role" onClick={() => go(name)} disabled={!!busy}>
                      <span className="lp-role-icon">{ROLE_ICON[u.role]}</span>
                      <span className="lp-role-text">
                        <b>{u.full_name}</b>
                        <span>{busy === name ? "Signing in…" : set.help[u.role]}</span>
                      </span>
                      <span className="lp-chev">
                        <Chevron />
                      </span>
                    </button>
                  ) : null;
                })}
              </div>

              <button className="lp-more" onClick={() => setOpen(set.id)}>
                Choose another station or role ({set.users.length} accounts)
              </button>
            </div>
          ))}
        </section>
      </main>

      {openSet && (
        <div className="lp-dlg-back" onClick={() => setOpen(null)}>
          <div className="lp-dlg" role="dialog" aria-modal="true" aria-label="All accounts" onClick={(e) => e.stopPropagation()}>
            <div className="lp-dlg-head">
              <h3>{openSet.title} · all {openSet.users.length} accounts</h3>
              <button className="lp-dlg-close" onClick={() => setOpen(null)} aria-label="Close">×</button>
            </div>
            <div className="lp-dlg-cols">
              {[["station_officer"], ["constable"], ["district_officer", "state_admin"]].map((roles) => (
                <div key={roles[0]}>
                  {roles.map((role) => {
                    const list = openSet.users.filter((u) => u.role === role);
                    return list.length ? (
                      <div key={role} className="lp-dlg-group">
                        <div className="lp-group-label">{list[0].role_label}</div>
                        {list.map((u) => (
                          <button key={u.username} className="lp-acc" onClick={() => go(u.username)} disabled={!!busy}>
                            <span>{busy === u.username ? "Signing in…" : short(u)}</span>
                            <span className="mono">{u.username}</span>
                          </button>
                        ))}
                      </div>
                    ) : null;
                  })}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
