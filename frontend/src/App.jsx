import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import useAuthStore from './hooks/useAuth'
import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import Predict from './pages/Predict'
import History from './pages/History'
import Accuracy from './pages/Accuracy'
import Quality from './pages/Quality'
import WatchPartyHome from './pages/WatchPartyHome'
import WatchPartyCreate from './pages/WatchPartyCreate'
import WatchPartyJoin from './pages/WatchPartyJoin'
import WatchPartyRoom from './pages/WatchPartyRoom'
import Layout from './components/Layout'

// Function: PrivateRoute
function PrivateRoute({ children }) {
  const token = localStorage.getItem('token')
  return token ? children : <Navigate to="/login" replace />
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
      <Routes>
        <Route path="/login"    element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/" element={
          <PrivateRoute>
            <Layout />
          </PrivateRoute>
        }>
          <Route index          element={<Dashboard />} />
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
    </BrowserRouter>
  )
}
