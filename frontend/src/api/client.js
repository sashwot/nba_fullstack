import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
})

export function getErrorMessage(err, fallback = 'Something went wrong') {
  const detail = err?.response?.data?.detail

  if (typeof detail === 'string') return detail

  if (Array.isArray(detail)) {
    return detail
      .map(item => {
        if (typeof item === 'string') return item
        if (item?.msg) return item.msg
        return null
      })
      .filter(Boolean)
      .join(', ') || fallback
  }

  if (detail?.msg) return detail.msg

  return fallback
}

// Attach token to every request
api.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Handle 401 globally
api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// Auth
export const register = (data) => api.post('/auth/register', data)
export const login    = (data) => api.post('/auth/login', data)
export const getMe    = ()     => api.get('/users/me')

// Predictions
export const predict        = (data) => api.post('/predictions/predict', data)
export const getHistory     = (page=1, per_page=10) =>
  api.get(`/predictions/history?page=${page}&per_page=${per_page}`)
export const getStats       = () => api.get('/predictions/stats')
export const getTeamRankings = (sport, teams) =>
  api.get('/predictions/team-rankings', { params: { sport, teams: teams.join(',') } })
export const deletePrediction = (id) => api.delete(`/predictions/${id}`)

// Data quality
export const getDataQuality = (sport) => api.get(`/data-quality/${sport}`)

// Watch parties
export const createParty = (data) => api.post('/parties', data)
export const listParties = () => api.get('/parties')
export const getParty = (id) => api.get(`/parties/${id}`)
export const joinParty = (invite_code) => api.post('/parties/join', { invite_code })
export const deleteParty = (id) => api.delete(`/parties/${id}`)
export const getMessages = (partyId, limit = 50) =>
  api.get(`/parties/${partyId}/messages`, { params: { limit } })
export const sendMessage = (partyId, content) =>
  api.post(`/parties/${partyId}/messages`, { content })
export const getMembers = (partyId) => api.get(`/parties/${partyId}/members`)

export default api
