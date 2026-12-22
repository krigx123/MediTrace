import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, can, useAuth } from "./auth";
import { useApi } from "./components/ui";
import ReviewBell, { useReviewSummary } from "./components/ReviewBell";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Medicines from "./pages/Medicines";
import Batches from "./pages/Batches";
import BatchDetail from "./pages/BatchDetail";
import Inventory from "./pages/Inventory";
import Transfers from "./pages/Transfers";
import Verify from "./pages/Verify";
import ExpiryAlerts from "./pages/ExpiryAlerts";
import Donations from "./pages/Donations";
import Prescriptions from "./pages/Prescriptions";
import MapPage from "./pages/MapPage";
import Counterfeit from "./pages/Counterfeit";
import Organizations from "./pages/Organizations";
import Audit from "./pages/Audit";
import Forecast from "./pages/Forecast";
import Reports from "./pages/Reports";
import Verification from "./pages/Verification";
import Terminal from "./pages/Terminal";

const NAV = [
  { section: "Overview" },
  { to: "/dashboard", label: "Dashboard", icon: "▦" },
  { to: "/verify", label: "Verify a batch", icon: "✓" },
  { to: "/map", label: "Network map", icon: "◎" },
  { section: "Supply chain" },
  { to: "/medicines", label: "Medicines", icon: "℞", feature: "medicines" },
  { to: "/batches", label: "Batches", icon: "▤", feature: "batches" },
  { to: "/inventory", label: "Inventory & transfer", icon: "⇄", feature: "inventory" },
  { to: "/transfers", label: "Custody history", icon: "⛓", feature: "transfers" },
  { section: "Safety & redistribution" },
  { to: "/expiry", label: "Expiry alerts", icon: "⏰", feature: "expiry" },
  { to: "/forecast", label: "Waste forecast", icon: "📉", feature: "forecast" },
  { to: "/donations", label: "Redistribution", icon: "♥", feature: "donations" },
  { to: "/prescriptions", label: "Prescription OCR", icon: "✎", feature: "prescriptions" },
  { to: "/counterfeit", label: "Counterfeit alerts", icon: "⚠", feature: "counterfeit" },
  { section: "Reports & governance" },
  { to: "/reports", label: "Reports", icon: "▥", feature: "reports" },
  { to: "/organizations", label: "Organisations", icon: "🏛", feature: "orgs" },
  { to: "/terminal", label: "DB terminal", icon: "⌨", feature: "terminal" },
  { to: "/verification", label: "Verification", icon: "✔", feature: "verification" },
  { to: "/audit", label: "Stock audit log", icon: "☰", feature: "audit" },
];

const TYPE_LABEL = { MANUFACTURER: "Manufacturer", DISTRIBUTOR: "Distributor", PHARMACY: "Pharmacy", NGO_CLINIC: "NGO / Clinic" };

function HealthFooter() {
  const h = useApi("/health");
  if (!h.data) return null;
  const dot = (ok) => <span className="status-dot" style={{ background: ok ? "#12a150" : "#d92d20" }} />;
  const bc = h.data.blockchain || {};
  return (
    <div className="footer-status">
      <span>{dot(h.data.mysql)}MySQL</span>
      <span>{dot(h.data.mongodb)}MongoDB</span>
      <span>{dot(bc.connected && bc.contract_deployed)}Blockchain {bc.connected ? `(chain ${bc.chain_id}, block ${bc.block})` : "offline"}</span>
      {bc.contract && <span className="mono">contract {bc.contract}</span>}
    </div>
  );
}

function Shell({ children }) {
  const { user, logout } = useAuth();
  const review = useReviewSummary(user.role === "INSPECTOR");
  const roleLabel = user.role === "INSPECTOR" ? "Regulatory inspector" : `${TYPE_LABEL[user.org_type]} · ${user.role.toLowerCase()}`;
  let lastSection = null;
  const items = [];
  for (const n of NAV) {
    if (n.section) { lastSection = n.section; continue; }
    if (n.feature && !can(user, n.feature)) continue;
    if (lastSection) { items.push(<div className="section" key={lastSection}>{lastSection}</div>); lastSection = null; }
    const badge = n.to === "/organizations" && review?.ready ? <span className="nav-badge" title={`${review.ready} waiting for review`}>{review.ready}</span> : null;
    items.push(<NavLink key={n.to} to={n.to}><span>{n.icon}</span>{n.label}{badge}</NavLink>);
  }
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">✚</div>MediTrace</div>
        <nav className="nav">{items}</nav>
      </aside>
      <main className="main">
        <div className="topbar">
          <div>
            {user.role !== "INSPECTOR" && user.verification_status !== "VERIFIED" && (
              <div className="alert warn" style={{ margin: 0 }}>
                {!user.details_complete
                  ? <>Finish setting up: add your licence, address and location so an inspector can verify you. <Link to="/verification"><b>Complete verification →</b></Link></>
                  : user.verification_status === "REJECTED"
                    ? <>An inspector rejected your details. <Link to="/verification"><b>Review and resubmit →</b></Link></>
                    : <>Your details are with an inspector for review. Until then you can't register batches or transfer stock. <Link to="/verification">View details</Link></>}
              </div>
            )}
          </div>
          <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
          {user.role === "INSPECTOR" && <ReviewBell sum={review} />}
          <div className="userchip">
            <div className="avatar">{user.username.slice(0, 2).toUpperCase()}</div>
            <div>
              <div style={{ fontWeight: 600 }}>{user.org_name || "CDSCO Inspectorate"}</div>
              <div className="muted small">{user.username} · {roleLabel}</div>
            </div>
            <button className="btn secondary sm" onClick={logout}>Log out</button>
          </div>
          </div>
        </div>
        {children}
        <HealthFooter />
      </main>
    </div>
  );
}

function Private({ children, feature }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div className="empty">Loading…</div>;
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname }} replace />;
  if (feature && !can(user, feature)) return <Shell><div className="alert error">You do not have access to this page.</div></Shell>;
  return <Shell>{children}</Shell>;
}

function PublicOrShell({ children }) {
  const { user, ready } = useAuth();
  if (!ready) return null;
  if (user) return <Shell>{children}</Shell>;
  return <div style={{ maxWidth: 1000, margin: "0 auto", padding: 24 }}>{children}</div>;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/verify" element={<PublicOrShell><Verify /></PublicOrShell>} />
        <Route path="/verify/:code" element={<PublicOrShell><Verify /></PublicOrShell>} />
        <Route path="/batch/:batchNo" element={<PublicOrShell><BatchDetail /></PublicOrShell>} />
        <Route path="/dashboard" element={<Private><Dashboard /></Private>} />
        <Route path="/map" element={<Private><MapPage /></Private>} />
        <Route path="/medicines" element={<Private feature="medicines"><Medicines /></Private>} />
        <Route path="/batches" element={<Private feature="batches"><Batches /></Private>} />
        <Route path="/inventory" element={<Private feature="inventory"><Inventory /></Private>} />
        <Route path="/transfers" element={<Private feature="transfers"><Transfers /></Private>} />
        <Route path="/expiry" element={<Private feature="expiry"><ExpiryAlerts /></Private>} />
        <Route path="/donations" element={<Private feature="donations"><Donations /></Private>} />
        <Route path="/prescriptions" element={<Private feature="prescriptions"><Prescriptions /></Private>} />
        <Route path="/counterfeit" element={<Private feature="counterfeit"><Counterfeit /></Private>} />
        <Route path="/verification" element={<Private><Verification /></Private>} />
        <Route path="/terminal" element={<Private feature="terminal"><Terminal /></Private>} />
        <Route path="/organizations" element={<Private feature="orgs"><Organizations /></Private>} />
        <Route path="/audit" element={<Private feature="audit"><Audit /></Private>} />
        <Route path="/forecast" element={<Private feature="forecast"><Forecast /></Private>} />
        <Route path="/reports" element={<Private feature="reports"><Reports /></Private>} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </AuthProvider>
  );
}
