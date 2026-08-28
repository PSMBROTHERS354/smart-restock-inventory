import axios from 'axios'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
})

export const productsApi = {
  list: (params) => http.get('/products', { params }).then((r) => r.data),
  get: (id) => http.get(`/products/${id}`).then((r) => r.data),
  create: (data) => http.post('/products', data).then((r) => r.data),
  update: (id, data) => http.patch(`/products/${id}`, data).then((r) => r.data),
  reorderRecommendations: (params) =>
    http.get('/products/reorder-recommendations', { params }).then((r) => r.data),
  reorderMetrics: (id) => http.get(`/products/${id}/reorder`).then((r) => r.data),
  anomalies: (id) => http.get(`/products/${id}/anomalies`).then((r) => r.data),
  allAnomalies: () => http.get('/products/anomalies/all').then((r) => r.data),
}

export const transactionsApi = {
  list: (params) => http.get('/transactions', { params }).then((r) => r.data),
  get: (id) => http.get(`/transactions/${id}`).then((r) => r.data),
  create: (data) => http.post('/transactions', data).then((r) => r.data),
}

export const alertsApi = {
  list: (params) => http.get('/alerts', { params }).then((r) => r.data),
}

export const suppliersApi = {
  list: () => http.get('/suppliers').then((r) => r.data),
  get: (id) => http.get(`/suppliers/${id}`).then((r) => r.data),
}

export const restocksApi = {
  list: (params) => http.get('/restocks', { params }).then((r) => r.data),
}

export const simulationApi = {
  status: () => http.get('/simulation/status').then((r) => r.data),
  tick: () => http.post('/simulation/tick').then((r) => r.data),
}

export const queryApi = {
  ask: (question) => http.post('/query', { question }).then((r) => r.data),
}

export const healthApi = {
  check: () => http.get('/health').then((r) => r.data),
}

export default http
