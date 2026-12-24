import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom"
import { Toaster } from "react-hot-toast"
import { TooltipProvider } from "@/components/ui/tooltip"
import { AppShell } from "@/components/AppShell"
import { useAuth } from "@/contexts/AuthContext"
import { Loader2 } from "lucide-react"

import Landing from "@/pages/Landing"
import Login from "@/pages/Login"
import Register from "@/pages/Register"
import Dashboard from "@/pages/Dashboard"
import Advisor from "@/pages/Advisor"
import MarketIntelligence from "@/pages/MarketIntelligence"
import GeospatialIntelligence from "@/pages/GeospatialIntelligence"
import LocalDemandIntelligence from "@/pages/LocalDemandIntelligence"
import CompetitorMapping from "@/pages/CompetitorMapping"
import NetworkCoverage from "@/pages/NetworkCoverage"
import Opportunities from "@/pages/Opportunities"
import Feasibility from "@/pages/Feasibility"
import Calculator from "@/pages/Calculator"
import Schemes from "@/pages/Schemes"
import Repayment from "@/pages/Repayment"
import FinancialAssistance from "@/pages/FinancialAssistance"
import Assistant from "@/pages/Assistant"
import Reports from "@/pages/Reports"
import SavedPlans from "@/pages/SavedPlans"
import Profile from "@/pages/Profile"
import Pricing from "@/pages/Pricing"
import Subscription from "@/pages/Subscription"
import Institutional from "@/pages/Institutional"
import Admin from "@/pages/Admin"
import StaticPage from "@/pages/StaticPage"
import NotFound from "@/pages/NotFound"

function FullScreenLoader() {
  return (
    <div className="grid min-h-screen place-items-center bg-canvas">
      <div className="flex flex-col items-center gap-3 text-muted">
        <Loader2 className="size-7 animate-spin text-forest-500" />
        <p className="text-sm font-medium">Loading your workspace…</p>
      </div>
    </div>
  )
}

function RequireAuth({ children, roles }: { children: React.ReactNode; roles?: string[] }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <FullScreenLoader />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (roles && !roles.includes(user.role) && user.role !== "administrator") {
    return <Navigate to="/dashboard" replace />
  }
  return <>{children}</>
}

function DashboardLayout() {
  return (
    <AppShell>
      <Outlet />
    </AppShell>
  )
}

function App() {
  return (
    <TooltipProvider delayDuration={200}>
      <Toaster
        position="top-right"
        toastOptions={{
          style: { borderRadius: "12px", background: "#fff", color: "#1c2b26", fontSize: "13px", border: "1px solid #DCE6DF" },
          success: { iconTheme: { primary: "#087653", secondary: "#fff" } },
        }}
      />
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/pricing" element={<Pricing />} />
        <Route path="/about" element={<StaticPage page="about" />} />
        <Route path="/contact" element={<StaticPage page="contact" />} />
        <Route path="/privacy" element={<StaticPage page="privacy" />} />
        <Route path="/terms" element={<StaticPage page="terms" />} />
        <Route path="/disclaimer" element={<StaticPage page="disclaimer" />} />

        <Route
          path="/dashboard"
          element={
            <RequireAuth>
              <DashboardLayout />
            </RequireAuth>
          }
        >
          <Route index element={<Dashboard />} />
          <Route path="advisor" element={<Advisor />} />
          <Route path="market" element={<MarketIntelligence />} />
          <Route path="geospatial" element={<GeospatialIntelligence />} />
          <Route path="demand" element={<LocalDemandIntelligence />} />
          <Route path="competitors" element={<CompetitorMapping />} />
          <Route path="network" element={<NetworkCoverage />} />
          <Route path="opportunities" element={<Opportunities />} />
          <Route path="feasibility" element={<Feasibility />} />
          <Route path="calculator" element={<Calculator />} />
          <Route path="schemes" element={<Schemes />} />
          <Route path="financial-assistance" element={<FinancialAssistance />} />
          <Route path="repayment" element={<Repayment />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="reports" element={<Reports />} />
          <Route path="reports/:reportId" element={<Reports />} />
          <Route path="subscription" element={<Subscription />} />
          <Route path="saved" element={<SavedPlans />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        <Route
          path="/institutional"
          element={
            <RequireAuth roles={["institutional_officer", "administrator"]}>
              <AppShell>
                <Institutional />
              </AppShell>
            </RequireAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireAuth roles={["administrator"]}>
              <AppShell>
                <Admin />
              </AppShell>
            </RequireAuth>
          }
        />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </TooltipProvider>
  )
}

export default App
