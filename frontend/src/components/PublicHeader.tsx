import { Link } from "react-router-dom";
import { ArrowLeft, Question } from "./LoginIcons";

// Top bar of the pages seen before signing in (sign-in and help).
export function PublicHeader({ back }: { back?: boolean }) {
  return (
    <header className="lp-top">
      <Link to="/login" className="lp-gov">
        <img src="/ap-emblem.png" alt="Andhra Pradesh Government emblem" width={58} height={60} />
        <span className="lp-gov-text">
          <b>Andhra Pradesh Government</b>
          <span>Prohibition &amp; Excise Department</span>
        </span>
      </Link>
      <div className="lp-top-right">
        <span className="lp-proto">Prototype</span>
        <span className="lp-divider" aria-hidden />
        {back ? (
          <Link to="/login" className="lp-help">
            <ArrowLeft /> Back to sign in
          </Link>
        ) : (
          <Link to="/help" className="lp-help">
            <Question /> Help &amp; Guide
          </Link>
        )}
      </div>
    </header>
  );
}
