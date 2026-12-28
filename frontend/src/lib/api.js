import axios from 'axios'

export const api = axios.create({ baseURL: '/api' })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const expired = error.response?.status === 401 && localStorage.getItem('token')
    if (expired) {
      localStorage.removeItem('token')
      window.dispatchEvent(new Event('signed-out'))
    }
    return Promise.reject(error)
  },
)

/** Turn any request error into one readable sentence. */
export function errorText(error) {
  const detail = error.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const field = detail[0].loc?.at(-1)?.toString().replaceAll('_', ' ')
    return `Check the ${field}: ${detail[0].msg}.`
  }
  return 'Cannot reach the server. Check that the backend is running on port 8000.'
}
