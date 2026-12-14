import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type User } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Icon } from "./Icon";

type SystemInfo = {
  llm_provider: string; model_reasoning: string | null; paid_api_approved: boolean | null;
  ai_spent_usd?: number | null; ai_limit_usd?: number | null; ai_stopped?: boolean | null; ai_stop_reason?: "limit" | "not_approved" | null;
};

/** Districts in the two data sets (as in the database). */
export const DISTRICT_NAME: Record<string, string> = {
  EG: "East Godavari", ELR: "Eluru", SKL: "Srikakulam", NTR: "NTR", CTR: "Chittoor",
};
export const ROLE_SHORT: Record<User["role"], string> = {
  station_officer: "SHO", constable: "Constable", district_officer: "District Officer", state_admin: "Commissioner's Office",
};
const ROLE_INITIALS: Record<User["role"], string> = {
  station_officer: "SH", constable: "PC", district_officer: "DO", state_admin: "CO",
};

/** Where the signed-in officer works: ["Korukonda P&E Station", "East Godavari District"]. */
export function placeOf(user: User): [string, string] {
  const district = user.district_id ? DISTRICT_NAME[user.district_id] ?? user.district_id : null;
  if (user.station) {
    const name = user.station.replace(/^Prohibition & Excise Station,\s*/, "");
    return [name + " P&E Station", district ? district + " District" : ""];
  }
  if (district) return [district + " District", "District office"];
  return ["All districts", "Commissioner's Office"];
}

function useTheme() {
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    try {
      return (localStorage.getItem("ufir.theme") as "light" | "dark") || "light";
    } catch {
      return "light";
    }
  });
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("ufir.theme", theme);
    } catch {
      /* ignore */
    }
  }, [theme]);
  return [theme, setTheme] as const;
}

export function Layout() {
  const { user, can, logout } = useAuth();
  const { t, lang, setLang } = useI18n();
  const [theme, setTheme] = useTheme();
  const [navOpen, setNavOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [q, setQ] = useState("");
  const nav = useNavigate();
  const loc = useLocation();
  const searchRef = useRef<HTMLInputElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  // Re-read every 20 seconds, so the spend shown follows the AI calls made on any screen.
  const sys = useQuery({ queryKey: ["system"], queryFn: () => api.get<SystemInfo>("/system"), refetchInterval: 20_000 });

  useEffect(() => {
    setNavOpen(false);
    setMenuOpen(false);
  }, [loc.pathname]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "/" && document.activeElement?.tagName !== "INPUT" && document.activeElement?.tagName !== "TEXTAREA") {
        e.preventDefault();
        searchRef.current?.focus();
      }
      if (e.key === "Escape") setMenuOpen(false);
    };
    const onClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onClick);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("mousedown", onClick);
    };
  }, []);

  if (!user) return null;
  const dept = user.dataset?.id === "dept";
  const [place, placeSub] = placeOf(user);
  const ai = sys.data?.llm_provider ?? "offline";
  const spend = sys.data?.ai_limit_usd != null
    ? ` · $${(sys.data.ai_spent_usd ?? 0).toFixed(2)} of $${sys.data.ai_limit_usd.toFixed(2)}` : "";
  const stopped = ai === "claude" && !!sys.data?.ai_stopped;
  const aiLabel = ai === "offline" ? "AI: off (fixed rules)"
    : stopped ? (sys.data?.ai_stop_reason === "limit" ? `AI: limit reached${spend} · fixed rules answering` : "AI: paused (not approved) · fixed rules answering")
    : ai === "claude" ? `AI: ${sys.data?.model_reasoning}${spend}` : "AI: on-prem model";
  const aiTitle = stopped
    ? (sys.data?.ai_stop_reason === "limit"
      ? "The spending limit set in .env is used up. No further Claude call will be made; the fixed rules answer instead. Raise UFIR_SPEND_LIMIT_USD in .env to continue."
      : "UFIR_PAID_API_APPROVED is false in .env, so no Claude call will be made.")
    : "Which model powers AI features";

  const link = (to: string, icon: string, label: string) => (
    <NavLink to={to} end={to === "/"}>
      <Icon name={icon} />
      {t(label)}
    </NavLink>
  );

  return (
    <div className={`app ${navOpen ? "nav-open" : ""}`}>
      <header className="appbar">
        <button className="btn ghost menu-btn" aria-label="Open menu" onClick={() => setNavOpen((v) => !v)}>
          <Icon name="menu" />
        </button>
        <NavLink to="/" className="appbar-gov" aria-label="u-FIR home">
          <img src="/ap-emblem.png" alt="" width={42} height={44} />
          <span className="appbar-gov-text">
            <b>Andhra Pradesh Government</b>
            <span>Prohibition &amp; Excise Department</span>
          </span>
        </NavLink>
        <span className="appbar-sep" aria-hidden />
        <span className="appbar-mark"><em>u</em>-FIR</span>

        <form
          className="search-box"
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            if (q.trim()) nav(`/search?q=${encodeURIComponent(q.trim())}`);
          }}
        >
          <Icon name="search" />
          <input
            ref={searchRef}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("Search names, vehicles, phones, case text…")}
            aria-label="Search"
          />
          <kbd>/</kbd>
        </form>

        <div className="appbar-right">
          <div className="appbar-place hide-md">
            <Icon name="pin" />
            <span>
              <b>{place}</b>
              <span>{placeSub}</span>
            </span>
          </div>
          <span className="appbar-sep hide-md" aria-hidden />
          <button className="icon-btn" onClick={() => setLang(lang === "en" ? "te" : "en")} aria-label={t("Language")} title={t("Language")}>
            {lang === "en" ? "తెలుగు" : "EN"}
          </button>
          <button className="icon-btn" onClick={() => setTheme(theme === "light" ? "dark" : "light")} aria-label={t("Night duty")} title={t("Night duty")}>
            <Icon name={theme === "light" ? "moon" : "sun"} size={17} />
          </button>
          <span className="appbar-sep" aria-hidden />
          <div className="user-menu" ref={menuRef}>
            <button className="user-btn" onClick={() => setMenuOpen((v) => !v)} aria-expanded={menuOpen} aria-haspopup="menu">
              <span className="avatar" aria-hidden>{ROLE_INITIALS[user.role]}</span>
              <span className="user-btn-text">
                <b>{user.full_name}</b>
                <span>{ROLE_SHORT[user.role]}</span>
              </span>
              <svg viewBox="0 0 24 24" width={16} height={16} fill="none" stroke="currentColor" strokeWidth={2} aria-hidden>
                <path d="M6 9l6 6 6-6" />
              </svg>
            </button>
            {menuOpen && (
              <div className="user-pop" role="menu">
                <div className="user-pop-head">
                  <b>{user.full_name}</b>
                  <span>{user.role_label}</span>
                  <span>{place}{placeSub ? ", " + placeSub : ""}</span>
                  <span className="mono">{user.username}</span>
                </div>
                <button role="menuitem" onClick={logout}>
                  <Icon name="logout" /> {t("Sign out")}
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="shell">
        <aside className="sidebar" aria-label="Main navigation">
          <nav className="nav">
            {link("/", "dashboard", "Dashboard")}
            {can("register_case") && link("/register", "plus", "Register a case")}
            {link("/cases", "folder", "Cases")}
            {link("/search", "search", "Search")}
            {can("view_reports") && link("/reports", "table", "Reports")}
            {can("edit_drafts") && link("/read", "doc", "Read an FIR")}
            {can("edit_drafts") && link("/papers", "folder", "Case papers")}
            <div className="nav-section">Intelligence</div>
            {link("/villages", "pin", "Villages & forecast")}
            {link("/map", "map", "Hotspot map")}
            {!dept && link("/networks", "network", "Networks")}
            {!dept && can("view_risk") && link("/risk", "risk", "Risk")}
            {link("/assistant", "chat", "Assistant")}
            <div className="nav-section">Governance</div>
            {!dept && (can("review_matches") || can("review_extraction")) && link("/review", "review", "Review")}
            {can("view_audit") && link("/audit", "audit", "Audit trail")}
            {link("/evaluation", "chart", "Evaluation")}
          </nav>
          <div className="sidebar-foot">
            <button className="nav-signout" onClick={logout}>
              <Icon name="logout" /> {t("Sign out")}
            </button>
          </div>
        </aside>

        <div className="main">
          <div className={`synthetic-ribbon ${dept ? "dept" : ""}`} role="note">
            <span>
              {dept ? (
                <>
                  <b>Department test data.</b> The department's own test register, loaded as given: counts match its sheet. Names
                  of accused are masked by the department. Anything made up is marked <b>Sample</b>.
                </>
              ) : (
                <>
                  <b>Sample data.</b> {t("Synthetic data — not real persons or cases")}. Used to show what the department's test
                  data cannot (linked people, networks). Legal sections are verified against official texts.
                </>
              )}
            </span>
            <span className={`chip ${ai === "offline" ? "ai-offline" : stopped ? "ai-stopped" : "ai-on"}`} title={aiTitle} role="status">
              <span className="dot" />
              {aiLabel}
            </span>
          </div>
          <main className="page" id="main">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
