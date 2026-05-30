import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import Layout from './components/Layout'

const Login = lazy(() => import('./pages/Login'))
const Register = lazy(() => import('./pages/Register'))
const Landing = lazy(() => import('./pages/Landing'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Predict = lazy(() => import('./pages/Predict'))
const History = lazy(() => import('./pages/History'))
const Accuracy = lazy(() => import('./pages/Accuracy'))
const Quality = lazy(() => import('./pages/Quality'))
const WatchPartyHome = lazy(() => import('./pages/WatchPartyHome'))
const WatchPartyCreate = lazy(() => import('./pages/WatchPartyCreate'))
const WatchPartyJoin = lazy(() => import('./pages/WatchPartyJoin'))
const WatchPartyRoom = lazy(() => import('./pages/WatchPartyRoom'))
const WatchPartyViewer = lazy(() => import('./pages/WatchPartyViewer'))

// Function: PrivateRoute
function PrivateRoute({ children }) {
  const token = localStorage.getItem('token')
  return token ? children : <Navigate to="/login" replace />
}

// Function: RouteFallback
function RouteFallback() {
  return (
    <main style={{
      minHeight: '100vh',
      display: 'grid',
      placeItems: 'center',
      background: 'var(--bg)',
      color: 'var(--text)',
      fontFamily: "'DM Sans', sans-serif",
    }}>
      <span>Loading...</span>
    </main>
  )
}

// Function: App
export default function App() {
  return (
    <BrowserRouter>
      <Toaster
        position="top-right"
        toastOptions={{
          style: {
            background: '#161b22',
            color: '#e6edf3',
            border: '1px solid #21262d',
            fontFamily: "'DM Sans', sans-serif",
          },
        }}
      />
      <Suspense fallback={<RouteFallback />}>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login"    element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/watchparty/view" element={<WatchPartyViewer />} />
          <Route element={
            <PrivateRoute>
              <Layout />
            </PrivateRoute>
          }>
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="predict" element={<Predict />} />
            <Route path="history" element={<History />} />
            <Route path="accuracy" element={<Accuracy />} />
            <Route path="quality" element={<Quality />} />
            <Route path="watchparty" element={<WatchPartyHome />} />
            <Route path="watchparty/create" element={<WatchPartyCreate />} />
            <Route path="watchparty/join" element={<WatchPartyJoin />} />
            <Route path="watchparty/:id" element={<WatchPartyRoom />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
