import { create } from 'zustand'
import { subscribeWithSelector } from 'zustand/middleware'

interface Signal {
  id: string
  symbol: string
  stock_name: string
  market: string
  signal_type: string
  direction: string
  confidence: number
  title: string
  description: string
  reason: string
  timestamp: string
}

interface AppState {
  // State
  isInitialized: boolean
  isLoading: boolean
  error: string | null
  
  // System
  healthStatus: any
  version: string
  
  // Signals
  signals: Signal[]
  signalsCount: number
  
  // Stocks
  watchlist: string[]
  stockQuotes: Record<string, any>
  
  // Actions
  initialize: () => Promise<void>
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  
  // Signals
  fetchSignals: () => Promise<void>
  setSignals: (signals: Signal[]) => void
  
  // Watchlist
  addToWatchlist: (symbol: string) => void
  removeFromWatchlist: (symbol: string) => void
  fetchQuotes: () => Promise<void>
}

// API Base URL - 从环境变量获取或使用默认值
const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export const useAppStore = create<AppState>()(
  subscribeWithListener((set, get) => ({
    // Initial state
    isInitialized: false,
    isLoading: false,
    error: null,
    healthStatus: null,
    version: '1.0.0',
    signals: [],
    signalsCount: 0,
    watchlist: ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA', '00700.HK', '09988.HK'],
    stockQuotes: {},
    
    // Initialize
    initialize: async () => {
      try {
        set({ isLoading: true, error: null })
        
        // Fetch health status
        const healthRes = await fetch(`${API_BASE}/health`)
        const healthData = await healthRes.json()
        
        set({ 
          healthStatus: healthData,
          isInitialized: true,
          isLoading: false 
        })
        
        // Fetch initial signals
        get().fetchSignals()
        
        // Fetch initial quotes
        get().fetchQuotes()
        
      } catch (error: any) {
        console.error('Initialize error:', error)
        set({ 
          error: error.message || 'Failed to initialize',
          isInitialized: true,
          isLoading: false 
        })
      }
    },
    
    setLoading: (loading) => set({ isLoading: loading }),
    setError: (error) => set({ error }),
    
    // Signals
    fetchSignals: async () => {
      try {
        const res = await fetch(`${API_BASE}/api/v1/signals?limit=50`)
        const data = await res.json()
        
        if (data.success) {
          set({ 
            signals: data.data.signals,
            signalsCount: data.data.count 
          })
        }
      } catch (error) {
        console.error('Fetch signals error:', error)
      }
    },
    
    setSignals: (signals) => set({ signals, signalsCount: signals.length }),
    
    // Watchlist
    addToWatchlist: (symbol) => {
      const { watchlist } = get()
      if (!watchlist.includes(symbol)) {
        set({ watchlist: [...watchlist, symbol] })
        get().fetchQuotes()
      }
    },
    
    removeFromWatchlist: (symbol) => {
      const { watchlist } = get()
      set({ watchlist: watchlist.filter(s => s !== symbol) })
    },
    
    fetchQuotes: async () => {
      const { watchlist } = get()
      if (watchlist.length === 0) return
      
      try {
        const res = await fetch(`${API_BASE}/api/v1/stocks/quotes`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ symbols: watchlist, market: 'us' })
        })
        
        const data = await res.json()
        
        if (data.success) {
          set({ stockQuotes: data.data })
        }
      } catch (error) {
        console.error('Fetch quotes error:', error)
      }
    },
  }))
)

// Helper for create with middleware
function subscribeWithListener<T>(
  listenerCreator: (set: (partial: Partial<T> | ((state: T) => Partial<T>)) => void, get: () => T) => T
) {
  return create<T>()(
    subscribeWithSelector(listenerCreator as any)
  )
}
