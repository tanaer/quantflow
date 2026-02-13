import { useEffect } from 'react'
import { Row, Col, Card, Statistic, Table, Tag, Space, Typography, Button, Spin, Alert } from 'antd'
import { ArrowUpOutlined, ArrowDownOutlined, ReloadOutlined } from '@ant-design/icons'
import { useAppStore } from '../../stores/appStore'

const { Title, Text } = Typography

const Dashboard: React.FC = () => {
  const { 
    signals, 
    signalsCount, 
    watchlist, 
    stockQuotes, 
    healthStatus,
    isLoading,
    error,
    fetchSignals,
    fetchQuotes
  } = useAppStore()

  // 计算统计
  const bullishSignals = signals.filter(s => s.direction === 'bullish').length
  const bearishSignals = signals.filter(s => s.direction === 'bearish').length
  const highConfidenceSignals = signals.filter(s => s.confidence >= 0.8).length

  // 信号表格列
  const signalColumns = [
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
      title: 'Signal',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: 'Direction',
      dataIndex: 'direction',
      key: 'direction',
      render: (direction: string) => {
        const color = direction === 'bullish' ? 'green' : direction === 'bearish' ? 'red' : 'default'
        return <Tag color={color}>{direction.toUpperCase()}</Tag>
      },
    },
    {
      title: 'Confidence',
      dataIndex: 'confidence',
      key: 'confidence',
      render: (confidence: number) => {
        const percent = (confidence * 100).toFixed(0)
        const color = confidence >= 0.8 ? 'green' : confidence >= 0.6 ? 'orange' : 'red'
        return <Tag color={color}>{percent}%</Tag>
      },
    },
    {
      title: 'Time',
      dataIndex: 'timestamp',
      key: 'timestamp',
      render: (time: string) => new Date(time).toLocaleString(),
    },
  ]

  // 自选股数据
  const watchlistData = watchlist.map(symbol => {
    const quote = stockQuotes[symbol] || {}
    const change = quote.change_percent || 0
    return {
      key: symbol,
      symbol,
      price: quote.close || 0,
      change,
      changePercent: `${change >= 0 ? '+' : ''}${change.toFixed(2)}%`,
      volume: quote.volume || 0,
    }
  })

  // 自选股表格列
  const watchlistColumns = [
    {
      title: 'Symbol',
      dataIndex: 'symbol',
      key: 'symbol',
      render: (text: string) => <Text strong>{text}</Text>,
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
            {isPositive ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
            {' '}{text}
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
  ]

  if (error) {
    return (
      <Alert
        message="Error"
        description={error}
        type="error"
        showIcon
        action={
          <Button size="small" onClick={() => window.location.reload()}>
            Retry
          </Button>
        }
      />
    )
  }

  return (
    <div>
      <Space style={{ marginBottom: 16 }} justify="space-between">
        <Title level={3} style={{ margin: 0 }}>Dashboard</Title>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => { fetchSignals(); fetchQuotes(); }}>
            Refresh
          </Button>
        </Space>
      </Space>

      {/* 统计卡片 */}
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="Total Signals"
              value={signalsCount}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="Bullish"
              value={bullishSignals}
              valueStyle={{ color: '#52c41a' }}
              prefix={<ArrowUpOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="Bearish"
              value={bearishSignals}
              valueStyle={{ color: '#ff4d4f' }}
              prefix={<ArrowDownOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="High Confidence"
              value={highConfidenceSignals}
              valueStyle={{ color: '#faad14' }}
            />
          </Card>
        </Col>
      </Row>

      {/* 信号列表和自选股 */}
      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={16}>
          <Card 
            title="Recent Signals" 
            extra={<a href="/signals">View All</a>}
          >
            <Table
              columns={signalColumns}
              dataSource={signals.slice(0, 10)}
              pagination={false}
              size="small"
              loading={isLoading}
            />
          </Card>
        </Col>
        <Col xs={24} lg={8}>
          <Card 
            title="Watchlist" 
            extra={<a href="/stocks">View All</a>}
          >
            <Table
              columns={watchlistColumns}
              dataSource={watchlistData}
              pagination={false}
              size="small"
              loading={isLoading}
            />
          </Card>
        </Col>
      </Row>

      {/* 系统状态 */}
      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col span={24}>
          <Card title="System Status">
            {healthStatus ? (
              <Space direction="vertical">
                <Text>Status: <Tag color="green">{healthStatus.status}</Tag></Text>
                <Text>Version: {healthStatus.version}</Text>
                <Text>Components: {Object.keys(healthStatus.components || {}).join(', ')}</Text>
              </Space>
            ) : (
              <Spin />
            )}
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export default Dashboard
