import { Routes, Route, Navigate } from 'react-router-dom'
import { useEffect } from 'react'
import { Layout } from 'antd'
import Dashboard from './pages/Dashboard'
import Stocks from './pages/Stocks'
import Signals from './pages/Signals'
import Alerts from './pages/Alerts'
import Settings from './pages/Settings'
import AppLayout from './components/Layout/AppLayout'
import { useAppStore } from './stores/appStore'

const { Content } = Layout

function App() {
  const { initialize, isInitialized } = useAppStore()

  useEffect(() => {
    initialize()
  }, [initialize])

  if (!isInitialized) {
    return (
      <div style={{ 
        display: 'flex', 
        justifyContent: 'center', 
        alignItems: 'center', 
        height: '100vh',
        background: '#f0f2f5'
      }}>
        <div style={{ textAlign: 'center' }}>
          <h1 style={{ color: '#1890ff', marginBottom: 16 }}>QuantFlow</h1>
          <p>Loading...</p>
        </div>
      </div>
    )
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <AppLayout>
        <Content style={{ padding: '24px', background: '#f0f2f5' }}>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/stocks" element={<Stocks />} />
            <Route path="/signals" element={<Signals />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="/settings" element={<Settings />} />
          </Routes>
        </Content>
      </AppLayout>
    </Layout>
  )
}

export default App
