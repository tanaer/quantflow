import { useState, useEffect } from 'react'
import { Table, Tag, Space, Button, Input, Card, Typography, Row, Col, Modal, message } from 'antd'
import { PlusOutlined, DeleteOutlined, SearchOutlined, ReloadOutlined } from '@ant-design/icons'
import { useAppStore } from '../stores/appStore'

const { Title, Text } = Typography
const { Search } = Input

const Stocks: React.FC = () => {
  const { watchlist, stockQuotes, addToWatchlist, removeFromWatchlist, fetchQuotes } = useAppStore()
  const [searchText, setSearchText] = useState('')

  // 过滤后的自选股
  const filteredStocks = watchlist.filter(symbol => 
    symbol.toLowerCase().includes(searchText.toLowerCase())
  )

  // 表格数据
  const tableData = filteredStocks.map(symbol => {
    const quote = stockQuotes[symbol] || {}
    const change = quote.change_percent || 0
    return {
      key: symbol,
      symbol,
      name: quote.name || symbol,
      price: quote.close || 0,
      change,
      changePercent: `${change >= 0 ? '+' : ''}${(change * 100).toFixed(2)}%`,
      volume: quote.volume || 0,
      marketCap: quote.market_cap || 0,
      pe: quote.pe_ratio || null,
      market: quote.market || 'us',
    }
  })

  const columns = [
    {
      title: 'Symbol',
      dataIndex: 'symbol',
      key: 'symbol',
      render: (text: string, record: any) => (
        <Space>
          <Text strong>{text}</Text>
          <Tag color={record.market === 'us' ? 'blue' : 'orange'}>
            {record.market.toUpperCase()}
          </Tag>
        </Space>
      ),
    },
    {
      title: 'Price',
      dataIndex: 'price',
      key: 'price',
      render: (price: number) => `$${price.toFixed(2)}`,
    },
    {
      title: 'Change',
      dataIndex: 'changePercent',
      key: 'change',
      render: (text: string, record: any) => {
        const isPositive = record.change >= 0
        return (
          <span style={{ color: isPositive ? '#52c41a' : '#ff4d4f' }}>
            {isPositive ? '+' : ''}{(record.change * 100).toFixed(2)}%
          </span>
        )
      },
    },
    {
      title: 'Volume',
      dataIndex: 'volume',
      key: 'volume',
      render: (volume: number) => volume ? (volume / 1000000).toFixed(2) + 'M' : '-',
    },
    {
      title: 'Market Cap',
      dataIndex: 'marketCap',
      key: 'marketCap',
      render: (cap: number) => cap ? (cap / 1e9).toFixed(2) + 'B' : '-',
    },
    {
      title: 'P/E',
      dataIndex: 'pe',
      key: 'pe',
      render: (pe: number | null) => pe ? pe.toFixed(2) : '-',
    },
    {
      title: 'Action',
      key: 'action',
      render: (_: any, record: any) => (
        <Button 
          type="text" 
          danger 
          icon={<DeleteOutlined />}
          onClick={() => removeFromWatchlist(record.symbol)}
        >
          Remove
        </Button>
      ),
    },
  ]

  const handleAddStock = (value: string) => {
    if (!value) return
    const symbol = value.toUpperCase().trim()
    if (watchlist.includes(symbol)) {
      message.warning('Stock already in watchlist')
      return
    }
    addToWatchlist(symbol)
    message.success(`Added ${symbol} to watchlist`)
  }

  return (
    <div>
      <Space style={{ marginBottom: 16 }} justify="space-between">
        <Title level={3} style={{ margin: 0 }}>Stock Monitor</Title>
        <Space>
          <Search
            placeholder="Search stocks"
            onSearch={setSearchText}
            style={{ width: 200 }}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchQuotes}>
            Refresh
          </Button>
        </Space>
      </Space>

      <Card>
        <Space style={{ marginBottom: 16 }}>
          <Search
            placeholder="Add stock symbol"
            enterButton={<PlusOutlined />}
            onSearch={handleAddStock}
            style={{ width: 300 }}
          />
        </Space>

        <Table
          columns={columns}
          dataSource={tableData}
          pagination={{ pageSize: 10 }}
        />
      </Card>
    </div>
  )
}

export default Stocks
