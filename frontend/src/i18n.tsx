// English / Telugu interface text. Telugu strings should be reviewed by a native speaker
// before any public demo.
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

type Lang = "en" | "te";

const TE: Record<string, string> = {
  Dashboard: "డ్యాష్‌బోర్డ్",
  Search: "శోధన",
  Cases: "కేసులు",
  "Case file": "కేసు ఫైల్",
  People: "వ్యక్తులు",
  Networks: "నెట్‌వర్క్‌లు",
  "Hotspot map": "హాట్‌స్పాట్ మ్యాప్",
  Risk: "ముప్పు అంచనా",
  Review: "సమీక్ష",
  Assistant: "సహాయకుడు",
  "Audit trail": "ఆడిట్ రికార్డు",
  Evaluation: "మూల్యాంకనం",
  "Sign out": "నిష్క్రమించండి",
  "Search names, vehicles, phones, case text…": "పేర్లు, వాహనాలు, ఫోన్లు, కేసు వివరాలు వెతకండి…",
  Accused: "నిందితులు",
  Seized: "స్వాధీనం",
  Vehicles: "వాహనాలు",
  Sections: "సెక్షన్లు",
  "Suggested sections": "సూచించిన సెక్షన్లు",
  Accept: "ఆమోదించండి",
  Reject: "తిరస్కరించండి",
  Summary: "సారాంశం",
  "Charge sheet": "ఛార్జ్ షీట్",
  "Case diary": "కేస్ డైరీ",
  Timeline: "కాలక్రమం",
  "Linked cases": "సంబంధిత కేసులు",
  "Names in records": "రికార్డుల్లో పేర్లు",
  "Repeat offenders": "పునరావృత నేరస్థులు",
  "Original documents": "అసలు పత్రాలు",
  "Needs attention": "శ్రద్ధ అవసరం",
  "Synthetic data — not real persons or cases": "కృత్రిమ డేటా — నిజమైన వ్యక్తులు లేదా కేసులు కావు",
  "Cases (all time)": "మొత్తం కేసులు",
  "Last 90 days": "గత 90 రోజులు",
  "Under investigation": "దర్యాప్తులో ఉన్నవి",
  "People on record": "రికార్డులో ఉన్న వ్యక్తులు",
  "Open reviews": "పెండింగ్ సమీక్షలు",
  "Recent cases": "ఇటీవలి కేసులు",
  "Cases per month": "నెలవారీ కేసులు",
  "Cases by offence": "నేరం వారీగా కేసులు",
  Hotspots: "హాట్‌స్పాట్‌లు",
  "Ask a question": "ప్రశ్న అడగండి",
  Send: "పంపండి",
  Language: "భాష",
  "Generate": "తయారుచేయండి",
  "Save edits": "మార్పులు సేవ్ చేయండి",
  Status: "స్థితి",
  Station: "స్టేషన్",
  Place: "స్థలం",
  Registered: "నమోదు తేదీ",
  Offence: "నేరం",
  "Why this score": "ఈ అంచనాకు కారణాలు",
  "Same person, written differently": "ఒకే వ్యక్తి, వేర్వేరు రాతలు",
  "Merge": "కలపండి",
  "Keep separate": "వేరుగా ఉంచండి",
  "Skip": "దాటవేయండి",
  "Night duty": "రాత్రి మోడ్",
};

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (s: string) => string }>({
  lang: "en",
  setLang: () => {},
  t: (s) => s,
});

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => {
    try {
      return (localStorage.getItem("ufir.lang") as Lang) || "en";
    } catch {
      return "en";
    }
  });
  useEffect(() => {
    document.documentElement.lang = lang;
    try {
      localStorage.setItem("ufir.lang", lang);
    } catch {
      /* ignore */
    }
  }, [lang]);
  const t = (s: string) => (lang === "te" ? TE[s] ?? s : s);
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
