# QuantFlow Frontend

This directory contains the React frontend application for QuantFlow.

## Project Structure

```
frontend/
├── src/
│   ├── components/       # Reusable UI components
│   │   ├── Layout/     # Layout components
│   │   ├── Charts/      # Chart components
│   │   └── common/      # Common components
│   ├── pages/           # Page components
│   │   ├── Dashboard/  # Main dashboard
│   │   ├── Stocks/     # Stock monitoring
│   │   ├── Signals/    # Signal analysis
│   │   ├── Alerts/     # Alert management
│   │   └── Settings/   # Settings
│   ├── services/        # API services
│   ├── stores/          # Zustand stores
│   ├── hooks/           # Custom hooks
│   ├── types/           # TypeScript types
│   ├── utils/           # Utility functions
│   ├── App.tsx          # Main app component
│   └── main.tsx         # Entry point
├── public/              # Static assets
├── index.html           # HTML template
├── vite.config.ts       # Vite configuration
└── tsconfig.json        # TypeScript configuration
```

## Development

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build
```

## Features

- **Dashboard**: System overview with key metrics and charts
- **Stock Monitoring**: Real-time stock quotes and watchlist
- **Signal Analysis**: Price mismatch signals with filtering
- **Alert Management**: Price alerts and notifications
- **Settings**: User preferences and API configuration
