import { Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from '@/components/layout/AppShell'
import { NAV_MODULES, SYSTEM_NAV, UNIVERSE_NAV } from '@/config/navigation'
import ModulePage from '@/routes/ModulePage'
import NotFound from '@/routes/NotFound'
import MarketIntelligence from '@/routes/MarketIntelligence'
import Scanner from '@/routes/Scanner'
import TechnicalAnalysis from '@/routes/TechnicalAnalysis'
import Universe from '@/routes/Universe'
import Research from '@/routes/Research'
import TradeAnalysis from '@/routes/TradeAnalysis'
import RiskManagement from '@/routes/RiskManagement'
import Portfolio from '@/routes/Portfolio'
import Overview from '@/routes/Overview'
import System from '@/routes/System'
import StrategyLab from '@/routes/StrategyLab'
import Journal from '@/routes/Journal'
import Agent from '@/routes/Agent'
import Login from '@/pages/Login'
import Register from '@/pages/Register'
import { useAuth } from '@/contexts/AuthContext'

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth()
  if (isLoading) return null
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      {/* Public routes */}
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      {/* Protected routes — all wrapped in PrivateRoute */}
      <Route
        element={
          <PrivateRoute>
            <AppShell />
          </PrivateRoute>
        }
      >
        <Route index element={<Overview />} />
        <Route path="/market-intelligence" element={<MarketIntelligence />} />
        <Route path="/scanner" element={<Scanner />} />
        <Route path="/technical-analysis" element={<TechnicalAnalysis />} />
        <Route path="/fundamental-news" element={<Research />} />
        <Route path="/ai-research" element={<TradeAnalysis />} />
        <Route path="/risk" element={<RiskManagement />} />
        <Route path="/portfolio" element={<Portfolio />} />
        <Route path="/strategy-lab" element={<StrategyLab />} />
        <Route path="/journal" element={<Journal />} />
        <Route path="/agent" element={<Agent />} />
        <Route path={UNIVERSE_NAV.path} element={<Universe />} />
        {NAV_MODULES.filter((m) => !m.available).map((module) => (
          <Route key={module.path} path={module.path} element={<ModulePage module={module} />} />
        ))}
        <Route path={SYSTEM_NAV.path} element={<System />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
