import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import './index.css'
import { Layout } from './components/Layout'
import Dashboard from './pages/Dashboard'
import Products from './pages/Products'
import Suppliers from './pages/Suppliers'
import Recommendations from './pages/Recommendations'
import Alerts from './pages/Alerts'
import Anomalies from './pages/Anomalies'
import Restocks from './pages/Restocks'
import Simulation from './pages/Simulation'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/products" element={<Products />} />
          <Route path="/suppliers" element={<Suppliers />} />
          <Route path="/recommendations" element={<Recommendations />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/anomalies" element={<Anomalies />} />
          <Route path="/restocks" element={<Restocks />} />
          <Route path="/simulation" element={<Simulation />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
